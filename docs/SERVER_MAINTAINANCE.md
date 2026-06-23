# App Management Cheat Sheet

## Root vs app user

The app is owned by user `hisqu`.  
If you are logged in as `root`, run commands as `hisqu` and from `/home/hisqu/app`.

Use this command pattern:

```bash
sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && <COMMAND>'
```

## 1. Standard update and rebuild

Use this for normal code updates.

* **Pull latest `dev`:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && git fetch origin && git checkout dev && git pull --ff-only origin dev'
  ```
* **Rebuild and start app:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose up -d --build'
  ```

## 1.1 Runtime settings for long ontology generation and live completion events

For the worker-safe progress tracking and SSE completion stream to work reliably under load:

* **Run backend with at least 2 workers**
* **Set proxy read/send timeouts to at least 900 seconds**
* **Disable proxy buffering for `/api/workflow/events/stream`**

Example Nginx location for SSE:

```nginx
location /api/workflow/events/stream {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 900s;
    proxy_send_timeout 900s;
}
```

Example backend command:

```bash
uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2
```

If backend workers repeatedly die and frontend shows `502 Bad Gateway`, set:

```bash
UVICORN_WORKERS=1
```

## 2. Deep update (force fresh dependencies)

Use this if fixes are not applied after a normal rebuild (for example VCS deps from `pyproject.toml`).

* **Step 1: Hard sync to remote `dev`:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && git fetch origin && git checkout dev && git reset --hard origin/dev'
  ```
* **Step 2: Stop and remove old containers:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose down --remove-orphans'
  ```
* **Step 3: Build with no cache:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose build --no-cache'
  ```
* **Step 4: Recreate and start:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose up -d --force-recreate'
  ```

## 3. Container management

* **Restart app containers:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose restart'
  ```
* **Stop/remove app containers only:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose down'
  ```
* **Stop/remove app containers and app volumes:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose down -v'
  ```

## 4. Monitoring and logs

* **App container status:**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose ps -a'
  ```
* **App logs (live):**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose logs -f'
  ```
* **Backend logs only (live, compose service):**
  ```bash
  sudo -u hisqu -H bash -lc 'cd /home/hisqu/app && docker compose logs -f backend'
  ```
* **Backend logs only (direct container name):**
  ```bash
  sudo docker logs -f hisqu_datamodel-backend-1
  ```
* **All server containers:**
  ```bash
  sudo -u hisqu -H bash -lc 'docker ps -a'
  ```

## 5. Safe global Docker cleanup

* **Remove dangling images:**
  ```bash
  sudo -u hisqu -H bash -lc 'docker image prune -f'
  ```
* **Remove stopped containers:**
  ```bash
  sudo -u hisqu -H bash -lc 'docker container prune -f'
  ```
* **Safe combined cleanup:**
  ```bash
  sudo -u hisqu -H bash -lc 'docker system prune -f'
  ```
