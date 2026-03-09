# App Management Cheat Sheet

> **Note:** Run these commands from `/home/hisqu/app`. If you are logged in as `root`, switch to the app user first by running `su - hisqu`, or prefix these commands with `sudo -u hisqu`.

## 🔄 1. Standard Updates & Rebuilds
Use these when you have minor code changes that do not affect dependencies.

* **Rebuild and apply changes:**
  ```bash
  docker compose up -d --build
  ```
* **Restart the containers (without rebuilding):**
  ```bash
  docker compose restart
  ```

## 💥 2. Deep Update (New Code + New Venv/Dependencies)
Use this sequence to pull the latest branches and force Docker to recreate the Python virtual environment from scratch using the newest links in your `pyproject.toml`.

* **Step 1: Get the absolute latest code (Discarding accidental local changes):**
  ```bash
  git fetch origin
  git reset --hard origin/dev
  ```
* **Step 2: Destroy old containers to prevent conflicts:**
  ```bash
  docker compose down --remove-orphans
  ```
* **Step 3: Force a clean build (Ignores cache, triggering a fresh `pip install`):**
  ```bash
  docker compose build --no-cache
  ```
* **Step 4: Start the app:**
  ```bash
  docker compose up -d --force-recreate
  ```

## 🗑️ 3. Container Management & Deletion

* **Delete containers for THIS app only:**
  ```bash
  docker compose down
  ```
* **Delete containers AND wipe all local data volumes for this app:**
  ```bash
  docker compose down -v
  ```

## 🔍 4. Monitoring & Status

* **Check status of THIS app's containers:**
  ```bash
  docker compose ps -a
  ```
* **Check status of ALL containers on the entire server:**
  ```bash
  docker ps -a
  ```
* **View real-time logs for this app (Press Ctrl+C to exit):**
  ```bash
  docker compose logs -f
  ```

## 🧹 5. Global Server Cleanup (Safe)
Use these to clear out "trash" from the server without touching running apps.

* **Delete all dangling `<none>` images:**
  ```bash
  docker image prune
  ```
* **Delete all stopped containers across the server:**
  ```bash
  docker container prune
  ```
* **The "All-in-One" Safe Clean (Removes stopped containers, dangling images, and build cache):**
  ```bash
  docker system prune
  ```