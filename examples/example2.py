import asyncio
import aiohttp

async def io_task():
    print("🌐 I/O: начинаем HTTP запрос")
    async with aiohttp.ClientSession() as session:
        async with session.get("https://tools-httpstatus.pickup-services.com/200?sleep=1000") as response:
            data = await response.text()
    print("🌐 I/O: HTTP запрос завершён")

async def cpu_task():
    print("⚙️  CPU: начинаем вычисления")
    # ❌ ПРОБЛЕМА: блокирует event loop
    result = sum(i * i for i in range(1000000))
    print(f"⚙️  CPU: вычисления завершены, результат: {result}")

async def timer_task():
    print("⏰ Таймер: начинаем ожидание")
    await asyncio.sleep(0.5)  # Таймер на 0.5 секунды
    print("⏰ Таймер: ожидание завершено")

async def main():
    await asyncio.gather(io_task(), cpu_task(), timer_task())

asyncio.run(main())
