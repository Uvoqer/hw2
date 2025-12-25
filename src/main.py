import asyncio
import json
from fastapi import FastAPI, Depends, HTTPException, WebSocket
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import init_db, get_session
from src.crud import get_tasks, get_task, create_task, update_task, delete_task
from src.schemas import TaskCreate, TaskUpdate, Task
from src.background import (
    background_worker,
    stop_background_worker,
    fetch_and_store_tasks,
)
from src.connections import manager

app = FastAPI()


@app.on_event("startup")
async def on_startup():
    await init_db()
    loop = asyncio.get_event_loop()
    loop.create_task(background_worker())


@app.on_event("shutdown")
def on_shutdown():
    stop_background_worker()


@app.get("/tasks")
async def read_tasks(db: AsyncSession = Depends(get_session)):
    return await get_tasks(db)


@app.get("/tasks/{task_id}")
async def read_task(task_id: int, db: AsyncSession = Depends(get_session)):
    task = await get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404)
    return task


@app.post("/tasks")
async def add_task(task: TaskCreate, db: AsyncSession = Depends(get_session)):
    new_task = await create_task(db, task)
    task_out = Task.model_validate(new_task)
    await manager.broadcast(
        json.dumps({"action": "created", "task": task_out.model_dump()})
    )
    return new_task


@app.patch("/tasks/{task_id}")
async def edit_task(
    task_id: int, task: TaskUpdate, db: AsyncSession = Depends(get_session)
):
    updated = await update_task(db, task_id, task)
    if not updated:
        raise HTTPException(status_code=404)
    task_out = Task.model_validate(updated)
    await manager.broadcast(
        json.dumps({"action": "updated", "task": task_out.model_dump()})
    )
    return updated


@app.delete("/tasks/{task_id}")
async def remove_task(task_id: int, db: AsyncSession = Depends(get_session)):
    deleted = await delete_task(db, task_id)
    if not deleted:
        raise HTTPException(status_code=404)
    await manager.broadcast(json.dumps({"action": "deleted", "task_id": task_id}))
    return {"ok": True}


@app.post("/task-generator/run")
async def run_generator():
    await fetch_and_store_tasks()
    return {"ok": True}


@app.websocket("/ws/tasks")
async def websocket_tasks(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except Exception:
        manager.disconnect(websocket)
