import asyncio
import aiohttp

async def fetch_data(session, url, delay_ms):
    print(f"📡 Начинаем HTTP запрос: {url}")

    # Реальный HTTP запрос - это I/O операция!
    async with session.get(f"https://tools-httpstatus.pickup-services.com/200?sleep={delay_ms}") as response:
        data = await response.text()
        print(f"✅ Завершён HTTP запрос: {url}, получено {len(data)} байт")
        return data

async def main():
    async with aiohttp.ClientSession() as session:
        # Запускаем две I/O корутины конкурентно
        task1 = asyncio.create_task(fetch_data(session, "api1", 2000))  # 2 сек
        task2 = asyncio.create_task(fetch_data(session, "api2", 1000))  # 1 сек

        results = await asyncio.gather(task1, task2)
        print(f"Результаты получены")

asyncio.run(main())
