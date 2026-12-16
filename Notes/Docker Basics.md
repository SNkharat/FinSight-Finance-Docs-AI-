# Docker Basics for FinSight

> Week 0 learning notes. Read top to bottom, and try every command yourself.
> Time needed: about 2 to 3 hours including the practice.

---

## 1. Why do we need Docker?

Imagine you build FinSight on your laptop. It needs:

- Python 3.12
- PostgreSQL 16
- Redis 7
- Node.js for React
- Tesseract for OCR (later)

Now a friend clones your repo. They have Python 3.10, no PostgreSQL, and a different Windows version. Nothing works. This is the famous **"it works on my machine"** problem.

**Docker solves this.** You put each piece of software in a "box" that contains everything it needs to run. The box runs the same way on your laptop, your friend's laptop, and on AWS or GCP.

```
Without Docker                     With Docker
--------------                     -----------
Install PostgreSQL manually        docker compose up
Install Redis manually             (everything starts, same version for everyone)
Fix version problems
Fix PATH problems
...
```

---

## 2. The four key words

| Word | Simple meaning | Real-life example |
|------|----------------|-------------------|
| **Image** | A read-only template / recipe for a box | A cake recipe |
| **Container** | A running box made from an image | The actual cake you baked |
| **Volume** | A storage place that survives when a container is deleted | A fridge where you keep the cake |
| **Docker Compose** | A file that starts many containers together | A party plan: cake + drinks + music |

### Image vs Container (most important idea)

- One **image** can create **many containers**, like one recipe can make many cakes.
- An image never changes. A container is a running copy that can change while it runs.
- If you delete a container, its changes are **lost** (unless you used a volume).

```
   postgres:16 (IMAGE)
        |
        |-- container 1: "finsight-db"
        |-- container 2: "test-db"
```

---

## 3. Docker Hub: where images come from

**Docker Hub** (https://hub.docker.com) is like an app store for images. Official images we will use:

| Image | Used for in FinSight |
|-------|----------------------|
| `postgres` / `pgvector/pgvector` | Database (pgvector adds vector search for RAG in Week 9) |
| `redis` | Message queue for Celery workers |
| `python` | Base for Django and FastAPI images |
| `node` | Base for the React app |

An image name has a **tag** after the colon, which is usually the version:

```
postgres:16        -> PostgreSQL version 16
redis:7-alpine     -> Redis 7 on Alpine Linux (very small image)
python:3.12-slim   -> Python 3.12, small version
```

> Tip: always write a version tag. If you write only `postgres`, Docker uses `latest`, which can change one day and break your project.

---

## 4. Your first commands

Open Docker Desktop first (it must be running). Then open the VS Code terminal.

### 4.1 Check Docker works

```bash
docker --version
docker run hello-world
```

`docker run hello-world` downloads a tiny image and runs it. If you see "Hello from Docker!", everything works.

### 4.2 Download an image

```bash
docker pull redis:7-alpine
docker images              # list images on your computer
```

### 4.3 Run a container

```bash
docker run -d --name my-redis -p 6379:6379 redis:7-alpine
```

What each part means:

| Part | Meaning |
|------|---------|
| `docker run` | Create and start a container |
| `-d` | "Detached": run in the background so your terminal stays free |
| `--name my-redis` | Give the container a friendly name |
| `-p 6379:6379` | Port mapping: `your laptop port : container port` |
| `redis:7-alpine` | The image to use |

### 4.4 See, stop, start, delete

```bash
docker ps                  # running containers
docker ps -a               # ALL containers, including stopped ones
docker logs my-redis       # see what the container printed
docker stop my-redis       # stop it
docker start my-redis      # start it again
docker rm -f my-redis      # delete it (-f = stop first if running)
```

### 4.5 Go inside a container

```bash
docker run -d --name my-redis -p 6379:6379 redis:7-alpine
docker exec -it my-redis redis-cli
```

Now you are inside Redis. Try:

```
SET company "FinSight"
GET company
exit
```

`exec -it` means "run a command inside this container, interactively, with a terminal". You will use this a lot with PostgreSQL in Week 1 (`psql`).

---

## 5. Ports: how your laptop talks to a container

A container is like a small separate computer. Its ports are closed to the outside by default. `-p` opens a door.

```
-p 5433:5432

Your laptop port 5433  ------->  container port 5432 (PostgreSQL)
```

Why would you use 5433 and not 5432? If PostgreSQL is **already installed** on your Windows machine, port 5432 is busy. So you map a different laptop port. The container does not care.

> Common error: `port is already allocated` means another program or container is already using that laptop port. Change the left number.

---

## 6. Environment variables: settings without changing code

Many images read settings from environment variables. Use `-e`:

```bash
docker run -d --name finsight-db \
  -e POSTGRES_USER=finsight \
  -e POSTGRES_PASSWORD=finsight123 \
  -e POSTGRES_DB=finsight \
  -p 5432:5432 \
  postgres:16
```

> On PowerShell, replace the `\` at line ends with a backtick `` ` ``, or write everything on one line.

Connect to it:

```bash
docker exec -it finsight-db psql -U finsight -d finsight
```

Inside psql:

```sql
CREATE TABLE vendor (id SERIAL PRIMARY KEY, name TEXT);
INSERT INTO vendor (name) VALUES ('Acme Supplies');
SELECT * FROM vendor;
\q
```

In FinSight, passwords and API keys will live in a `.env` file, which is **never** committed to Git. We commit a `.env.example` with fake values instead.

---

## 7. Volumes: keep your data safe

Try this experiment (it teaches the most important lesson):

```bash
docker rm -f finsight-db
# run the same "docker run" command from section 6 again
docker exec -it finsight-db psql -U finsight -d finsight -c "SELECT * FROM vendor;"
```

Result: **`relation "vendor" does not exist`**. Your table is gone, because the data lived inside the deleted container.

### Fix: use a volume

```bash
docker volume create finsight-data

docker run -d --name finsight-db \
  -e POSTGRES_USER=finsight \
  -e POSTGRES_PASSWORD=finsight123 \
  -e POSTGRES_DB=finsight \
  -p 5432:5432 \
  -v finsight-data:/var/lib/postgresql/data \
  postgres:16
```

`-v finsight-data:/var/lib/postgresql/data` means "save the folder where PostgreSQL keeps its data into the volume `finsight-data`".

Now create the table again, delete the container, recreate it with the same `-v`, and the table will **still be there**.

### Two types of volumes

| Type | Example | Used for |
|------|---------|----------|
| **Named volume** | `-v finsight-data:/var/lib/postgresql/data` | Database data. Docker manages where it is stored. |
| **Bind mount** | `-v ./backend:/app` | Your code. Edit a file in VS Code and the container sees the change instantly. Great for development. |

```bash
docker volume ls                # list volumes
docker volume rm finsight-data  # delete a volume (data is gone forever!)
```

---

## 8. Dockerfile: build your own image

Official images give us PostgreSQL and Redis. But for **our own code** (Django, FastAPI, React) we must build our own image. A **Dockerfile** is the recipe.

Example: a tiny FastAPI app (similar to what `ai-service/` will be).

**`main.py`**
```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok", "service": "finsight-ai"}
```

**`requirements.txt`**
```
fastapi
uvicorn
```

**`Dockerfile`**
```dockerfile
# 1. Start from an official Python image
FROM python:3.12-slim

# 2. Set the working folder inside the container
WORKDIR /app

# 3. Copy requirements first and install them
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. Copy the rest of the code
COPY . .

# 5. Tell people which port the app uses (documentation only)
EXPOSE 8001

# 6. The command that runs when the container starts
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
```

Build and run:

```bash
docker build -t finsight-ai:v1 .
docker run -d --name ai -p 8001:8001 finsight-ai:v1
```

Open http://localhost:8001/health in your browser. You should see `{"status":"ok","service":"finsight-ai"}`.

### Dockerfile instructions explained

| Instruction | What it does |
|-------------|--------------|
| `FROM` | The base image to start from. Always the first line. |
| `WORKDIR` | Like `cd`, and creates the folder if missing. |
| `COPY` | Copy files from your laptop into the image. |
| `RUN` | Run a command **while building** the image (install packages). |
| `ENV` | Set an environment variable. |
| `EXPOSE` | Note which port the app uses. Does not open it; `-p` does that. |
| `CMD` | The command to run **when the container starts**. |

> `RUN` happens at **build** time. `CMD` happens at **run** time. Beginners often mix these up.

### Why copy `requirements.txt` before the code? (layers and cache)

Each instruction creates a **layer**. Docker caches layers. If a layer's input did not change, Docker reuses it.

- Your code changes often. Your requirements change rarely.
- By copying `requirements.txt` first, `pip install` is cached. Rebuilds take seconds, not minutes.
- If you did `COPY . .` first, every small code change would re-install all packages.

### Why `--host 0.0.0.0`?

Inside a container, `127.0.0.1` means "only this container". `0.0.0.0` means "accept connections from outside the container", so your laptop can reach it.

### .dockerignore

Like `.gitignore`, but for Docker. It stops big or secret files from being copied into the image:

```
.env
__pycache__/
*.pyc
.venv/
node_modules/
.git/
```

---

## 9. Networks: how containers talk to each other

Django (in one container) must talk to PostgreSQL (in another container). How does Django find the database?

When containers are on the same Docker **network**, they can find each other **by name**:

```
Django container  --->  host="db", port=5432   --->  container named "db"
```

So inside Docker, Django's database host is **`db`**, not `localhost`.

> This is one of the most common beginner mistakes: inside a container, `localhost` means the container itself, not your laptop or other containers.

| Who is connecting | Host to use |
|-------------------|-------------|
| Your laptop (pgAdmin, DBeaver, Django run outside Docker) | `localhost` and the **left** port of `-p` |
| Another container (Django in Docker, Celery) | The **service name** (`db`) and the **container** port (5432) |

Docker Compose creates this network automatically, which is why we rarely make networks by hand.

---

## 10. Docker Compose: start everything with one command

Typing long `docker run` commands for 5 services is painful. **Docker Compose** lets you describe all services in one YAML file, `docker-compose.yml`, and start them together.

Here is a small example, close to what you will build for Week 0:

```yaml
services:
  db:
    image: pgvector/pgvector:pg16      # PostgreSQL 16 + pgvector extension
    container_name: finsight-db
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    container_name: finsight-redis
    ports:
      - "6379:6379"

volumes:
  pgdata:
```

And a `.env` file in the same folder (not committed to Git):

```
POSTGRES_USER=finsight
POSTGRES_PASSWORD=finsight123
POSTGRES_DB=finsight
```

Compose reads `.env` automatically and replaces `${POSTGRES_USER}` etc.

### Understanding the file

| Key | Meaning |
|-----|---------|
| `services` | The list of containers. Each name (`db`, `redis`) is also its hostname on the network. |
| `image` | Use a ready-made image. |
| `build` | Build from a Dockerfile instead (we'll use this for Django/FastAPI), e.g. `build: ./backend` |
| `environment` | Same as `-e` |
| `ports` | Same as `-p` |
| `volumes` | Same as `-v`. Named volumes must also be listed at the bottom. |
| `healthcheck` | A command Docker runs to check the service is really ready |
| `depends_on` | Start order, e.g. Django `depends_on: db` |

### Later, Django will be added like this (preview, Week 1+)

```yaml
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    env_file: .env
    volumes:
      - ./backend:/app             # bind mount: live code reload
    depends_on:
      db:
        condition: service_healthy # wait until PostgreSQL is really ready
```

### Compose commands

```bash
docker compose up              # start all, show logs in terminal (Ctrl+C to stop)
docker compose up -d           # start all in background
docker compose ps              # status of services
docker compose logs -f db      # follow logs of one service
docker compose exec db psql -U finsight -d finsight   # go inside a service
docker compose stop            # stop, keep containers
docker compose down            # stop and delete containers (volumes are KEPT)
docker compose down -v         # also delete volumes (database data is GONE!)
docker compose up -d --build   # rebuild images after changing a Dockerfile
```

> Note: it's `docker compose` (with a space), the new version. Old tutorials write `docker-compose` (with a dash); it works the same way.

---

## 11. How Docker fits into FinSight (the big picture)

```
docker-compose.yml
 |
 |-- db          PostgreSQL + pgvector   (Week 0)
 |-- redis       Queue for Celery        (Week 0)
 |-- backend     Django API              (Week 1-2)
 |-- worker      Celery worker           (Week 4)
 |-- beat        Celery scheduler        (Week 6)
 |-- ai-service  FastAPI OCR/ML/RAG      (Week 4)
 |-- frontend    React (Vite)            (Week 3)
```

One command, `docker compose up`, and the whole platform runs. That is the Week 12 goal: "someone else can clone the repo and run it with one command".

---

## 12. Common errors and fixes (Windows)

| Error | Cause | Fix |
|-------|-------|-----|
| `error during connect ... pipe/docker_engine` | Docker Desktop is not running | Open Docker Desktop and wait until it says "running" |
| `port is already allocated` | Port in use on your laptop | Stop the other program, or change the left port: `"5433:5432"` |
| `container name "/x" is already in use` | Old container with same name exists | `docker rm -f x` |
| Django can't connect to `localhost:5432` | Inside Docker, `localhost` is the container itself | Use the service name: `db` |
| Changed `POSTGRES_PASSWORD` but login fails | Password is only set the first time the volume is created | `docker compose down -v` then `up` again (deletes data!) |
| Code change not visible | Image was not rebuilt | `docker compose up -d --build`, or use a bind mount |
| Disk getting full | Old images and containers | `docker system prune` (removes unused stuff; read the warning) |

---

## 13. Practice exercises

Do these in order. Tick each one when done.

- [ ] **Ex 1.** Run `hello-world`. Then list all containers with `docker ps -a` and delete it.
- [ ] **Ex 2.** Run Redis, go inside with `redis-cli`, set and get a key.
- [ ] **Ex 3.** Run PostgreSQL **without** a volume, create a table, delete the container, and see the data is lost.
- [ ] **Ex 4.** Repeat with a named volume and see the data survive.
- [ ] **Ex 5.** Build the FastAPI image from section 8 and open `/health` in your browser.
- [ ] **Ex 6.** Change the message in `main.py`, rebuild, and notice the `pip install` step says `CACHED`.
- [ ] **Ex 7.** Write the `docker-compose.yml` from section 10 in a test folder, run `docker compose up -d`, and connect with `docker compose exec db psql ...`.
- [ ] **Ex 8.** Run `docker compose down`, then `up` again: data still there. Then `down -v`, then `up`: data gone. Now you understand volumes.

> Do the exercises in a scratch folder **outside** the FinSight repo, so practice files don't get committed. We will create the real FinSight files together afterwards.

---

## 14. Self-check quiz

Answer without looking. Answers are below.

1. What is the difference between an image and a container?
2. What does `-p 5433:5432` mean?
3. Why is data lost when you delete a container, and how do you prevent it?
4. What is the difference between `RUN` and `CMD`?
5. Why do we copy `requirements.txt` before the rest of the code?
6. Inside Docker Compose, what hostname should Django use to reach PostgreSQL?
7. What is the difference between `docker compose down` and `docker compose down -v`?
8. Why should `.env` never be committed to Git?

<details>
<summary>Answers</summary>

1. An image is a read-only template (recipe). A container is a running instance made from it (the cake).
2. Laptop port 5433 forwards to port 5432 inside the container.
3. Data is stored in the container's own writable layer, which is deleted with it. Use a volume (`-v name:/path`).
4. `RUN` runs at build time (e.g. install packages). `CMD` runs when the container starts.
5. To use the layer cache: dependencies are only re-installed when `requirements.txt` changes.
6. The service name, e.g. `db`.
7. `down` deletes containers but keeps volumes (data). `down -v` also deletes volumes (data lost).
8. It contains passwords and API keys. Anyone who sees the repo could use them. Commit `.env.example` with fake values instead.

</details>

---

## 15. Cheat sheet

```bash
# Images
docker pull IMAGE:TAG          docker images          docker rmi IMAGE
docker build -t NAME:TAG .

# Containers
docker run -d --name N -p H:C -e KEY=VAL -v VOL:/path IMAGE
docker ps / docker ps -a       docker logs -f N       docker exec -it N sh
docker stop N / start N        docker rm -f N

# Volumes
docker volume ls               docker volume rm VOL

# Compose
docker compose up -d           docker compose ps      docker compose logs -f SERVICE
docker compose exec SERVICE sh docker compose down    docker compose down -v
docker compose up -d --build

# Cleanup
docker system prune
```

---

## 16. Where to learn more (optional)

- Official "Get started" guide: https://docs.docker.com/get-started/
- Compose file reference: https://docs.docker.com/compose/compose-file/
- Play with Docker (browser playground): https://labs.play-with-docker.com/

**Next step after this:** come back and we will write the real `docker-compose.yml`, `.env.example` and `.gitignore` for FinSight on the `feature/week0-monorepo` branch.
