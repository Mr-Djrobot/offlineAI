FROM aegis-python-node-playwright:local
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
COPY requirements.lock requirements-encoder.txt ./
COPY deploy/private/wheels /wheels
RUN python -m pip install --no-index --find-links /wheels -r requirements.lock -r requirements-encoder.txt
COPY backend/*.py backend/
COPY frontend/dist/ frontend/dist/
COPY execution/package.json execution/pnpm-lock.yaml execution/approved.ts.in execution/TransferTest.java.in execution/transfer.html execution/
COPY deploy/private/pnpm-store /store
RUN pnpm --dir execution install --offline --store-dir /store --frozen-lockfile --ignore-scripts && mkdir -p execution/jobs
USER 10001:10001
