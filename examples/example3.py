import asyncio
import aiohttp
import aiofiles

async def file_io_task():
    print("📁 Начинаем чтение файла")
    async with aiofiles.open('/etc/passwd', 'r') as f:
        content = await f.read()
    print(f"📁 Файл прочитан: {len(content)} символов")

async def network_io_task():
    print("🌐 Начинаем сетевой запрос")
    async with aiohttp.ClientSession() as session:
        async with session.get("https://tools-httpstatus.pickup-services.com/200?sleep=800") as response:
            data = await response.text()
    print(f"🌐 Сетевой запрос завершён: {len(data)} символов")

async def timer_task():
    print("⏰ Запускаем таймер на 0.3 секунды")
    await asyncio.sleep(0.3)
    print("⏰ Таймер сработал")

async def main():
    await asyncio.gather(file_io_task(), network_io_task(), timer_task())

asyncio.run(main())
