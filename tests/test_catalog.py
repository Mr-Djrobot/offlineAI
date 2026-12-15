from test_portal import PortalBase

class Catalog(PortalBase):
    def test_asset_revision_and_scope(self):
        self.login()
        self.project()
        url="/api/v1/projects/1/assets"
        body=dict(revision=0,name="Transfer",kind="Test cases",content="Verify limits")
        first=self.client.post(url,json=body)
        self.assertEqual(first.status_code,200,first.text)
        item=first.json()["items"][0]
        body.update(id=item["id"],revision=1,content="Verify lower and upper limits")
        second=self.client.post(url,json=body)
        self.assertEqual(second.status_code,200,second.text)
        self.assertEqual(second.json()["items"][0]["history"][0]["content"],"Verify limits")
        self.assertEqual(self.client.post(url,json=body).status_code,409)
        self.assertEqual(self.client.get("/api/v1/projects/99/assets").status_code,404)

    def test_connections_reject_remote_target(self):
        self.login()
        self.project()
        response=self.client.post("/api/v1/projects/1/connections",json={"device":{"endpoint":"https://example.com"}})
        self.assertEqual(response.status_code,422)
