import asyncio
import httpx

from src.crud import create_task
from src.schemas import TaskCreate
from src.database import get_db_session


_background_task_running = False


async def fetch_and_store_tasks():
    session = get_db_session()
    try:
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.get(
                    "https://gist.githubusercontent.com/Uvoqer/967a5cc6cec299c06d9ab036cc3569ea/raw/3a0f49120a032069b614ad3783702ba53e381716/tasks.json"
                )
                if resp.status_code == httpx.codes.OK:
                    for item in resp.json():
                        await create_task(
                            session,
                            TaskCreate(
                                title=item["title"], completed=item["completed"]
                            ),
                        )
            except Exception:
                pass
    finally:
        await session.close()


async def background_worker():
    global _background_task_running
    _background_task_running = True
    while _background_task_running:
        await fetch_and_store_tasks()
        await asyncio.sleep(300)


def stop_background_worker():
    global _background_task_running
    _background_task_running = False
