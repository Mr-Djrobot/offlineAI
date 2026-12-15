"""Versioned project assets used by the explorer."""
import secrets
import json
import os
import re
from pathlib import Path
import httpx
import time
import sqlalchemy as sa
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from .db import projects, workspace, audit


class Asset(BaseModel):
    revision: int
    id: str = ""
    directory: str = Field(default="Banking", min_length=1, max_length=80)
    suite: str = Field(default="Regression", min_length=1, max_length=80)
    version: str = Field(default="1", min_length=1, max_length=40)
    kind: str = Field(pattern="^(Test cases|Elements|RAG docs|API mocking|Test data|Code)$")
    name: str = Field(min_length=1, max_length=120)
    content: str = Field(max_length=64000)


def register(app, current, get_engine):
    @app.api_route("/api/v1/projects/{pid}/connections", methods=["GET","POST"])
    def connections(pid:int, request:Request, body:dict|None=None):
        with get_engine().begin() as c:
            user=current(c,request)
            if not c.scalar(sa.select(projects.c.id).where(projects.c.id==pid,projects.c.owner==user.name)):
                raise HTTPException(404,"Project unavailable")
            row=c.execute(sa.select(workspace).where(workspace.c.project==pid)).first()
            data=row.data if row else dict(requirements=[],cases=[],runs=[],repairs=[])
            if request.method=="POST" and body and "model" in body:
                if user.role!="editor" or request.headers.get("x-aegis")!="portal":
                    raise HTTPException(403,"Editor required")
                choice=body["model"]
                provider=choice.get("provider")
                address={"Ollama":"http://127.0.0.1:11434/api/tags","llama.cpp":"http://127.0.0.1:18182/v1/models"}.get(provider)
                if not address:raise HTTPException(422,"Unsupported local provider")
                try:
                    response=httpx.get(address,timeout=3,trust_env=False)
                    response.raise_for_status()
                    names=[v["name"] for v in response.json()["models"]] if provider=="Ollama" else [v["id"] for v in response.json()["data"]]
                except (httpx.HTTPError,ValueError,KeyError):
                    raise HTTPException(422,"Local model service is unavailable")
                if choice.get("name") not in names:raise HTTPException(422,"Model is not installed")
                data["model_choice"]={"provider":provider,"name":choice["name"]}
                if row:
                    changed=c.execute(workspace.update().where(workspace.c.project==pid,workspace.c.revision==row.revision).values(data=data,revision=row.revision+1))
                    if changed.rowcount!=1:raise HTTPException(409,"Project changed")
                else:c.execute(workspace.insert().values(project=pid,data=data,revision=1))
                audit(c,user.name,f"project.{pid}.model.selected")
                return {"selected":data["model_choice"]}
            if request.method=="POST":
                if user.role!="editor" or request.headers.get("x-aegis")!="portal":
                    raise HTTPException(403,"Editor required")
                cfg=(body or {}).get("device",{})
                if not re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}",cfg.get("endpoint","")):
                    raise HTTPException(422,"Use a local Appium address such as http://127.0.0.1:4723")
                if cfg.get("platform") not in ("Android","iOS") or not all(isinstance(cfg.get(k),str) and 0<len(cfg[k])<200 for k in ("name","udid","app","locator","expected")):
                    raise HTTPException(422,"Complete the device fields")
                try:
                    response=httpx.get(cfg["endpoint"]+"/status",timeout=5,trust_env=False)
                    response.raise_for_status()
                    if not isinstance(response.json().get("value"),dict):
                        raise ValueError()
                except (httpx.HTTPError,ValueError):
                    raise HTTPException(422,"Appium did not return a valid status. Start the server and check its port.")
                cfg["owner"]=user.name
                data.setdefault("devices",{})[cfg["name"]]=cfg
                if row:
                    updated=c.execute(workspace.update().where(workspace.c.project==pid,workspace.c.revision==row.revision).values(data=data,revision=row.revision+1))
                    if updated.rowcount!=1:raise HTTPException(409,"Project changed")
                else:c.execute(workspace.insert().values(project=pid,data=data,revision=1))
                audit(c,user.name,f"project.{pid}.device.configured")
            models=[]
            for f in (Path(__file__).resolve().parents[1]/".models").glob("*.gguf"):
                models.append(dict(name=f.name,size=f.stat().st_size,source="GGUF file",available=False))
            try:
                response=httpx.get("http://127.0.0.1:18182/v1/models",timeout=2,trust_env=False)
                response.raise_for_status()
                models.extend(dict(name=v["id"],source="llama.cpp",available=True) for v in response.json()["data"])
            except (httpx.HTTPError,ValueError,KeyError):pass
            try:
                response=httpx.get("http://127.0.0.1:11434/api/tags",timeout=2,trust_env=False)
                response.raise_for_status()
                models.extend(dict(name=v["name"],source="Ollama",available=True,size=v.get("size")) for v in response.json()["models"])
            except (httpx.HTTPError,ValueError,KeyError):pass
            return dict(devices=list(data.get("devices",{}).values()),models=models,selected=data.get("model_choice"))

    @app.api_route("/api/v1/projects/{pid}/assets", methods=["GET", "POST"])
    def assets(pid: int, request: Request, body: Asset | None = None):
        with get_engine().begin() as c:
            user = current(c, request)
            if not c.scalar(sa.select(projects.c.id).where(projects.c.id == pid, projects.c.owner == user.name)):
                raise HTTPException(404, "Project unavailable")
            row = c.execute(sa.select(workspace).where(workspace.c.project == pid)).first()
            data = row.data if row else dict(requirements=[], cases=[], runs=[], repairs=[])
            rev = row.revision if row else 0
            items = data.setdefault("assets", [])
            if request.method == "GET":
                return dict(items=items, revision=rev)
            if user.role != "editor" or request.headers.get("x-aegis") != "portal":
                raise HTTPException(403, "Editor required")
            if not body or body.revision != rev:
                raise HTTPException(409, "Project changed. Reload before saving.")
            item = next((v for v in items if v["id"] == body.id), None)
            if body.id and not item:
                raise HTTPException(404, "Asset unavailable")
            history = item.get("history", []) if item else []
            if item:
                history = history + [{k:v for k,v in item.items() if k != "history"}]
                items.remove(item)
            items.append({**body.model_dump(exclude={"revision"}), "id":body.id or secrets.token_hex(12),
                          "history":history, "at":int(time.time()), "actor":user.name, "approved":False})
            if row:
                changed=c.execute(workspace.update().where(workspace.c.project==pid,workspace.c.revision==rev).values(data=data,revision=rev+1))
                if changed.rowcount!=1:
                    raise HTTPException(409,"Project changed")
            else:
                c.execute(workspace.insert().values(project=pid,data=data,revision=1))
            audit(c,user.name,f"project.{pid}.asset.saved")
            return dict(items=items,revision=rev+1)
