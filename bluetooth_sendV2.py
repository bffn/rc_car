import asyncio
from bleak import BleakScanner, BleakClient
import keyboard  # pip install keyboard

# UUID Nordic UART
UART_SERVICE_UUID = "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
UART_RX_CHAR_UUID = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"  # Write
UART_TX_CHAR_UUID = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"  # Notify

DEVICE_NAME = "PicoW"  # ← замени на имя твоего устройства

async def clear_queue(queue: asyncio.Queue):
    while not queue.empty():
        try:
            queue.get_nowait()
            queue.task_done()
        except asyncio.QueueEmpty:
            break

def handle_rx(sender: int, data: bytearray):
    """Обработчик уведомлений (Notify)"""
    try:
        print(f"[{sender}] {data.decode(errors='ignore')}")
    except Exception:
        print(f"[{sender}] RAW:", data)

async def read_keys(queue: asyncio.Queue):
    """Асинхронное считывание клавиш через keyboard в отдельном потоке"""
    loop = asyncio.get_event_loop()
    while True:
        key = await loop.run_in_executor(None, keyboard.read_event)
        if key.event_type == keyboard.KEY_DOWN:
            await queue.put(key.name)  # помещаем имя клавиши в очередь

async def run():
    print("🔍 Сканирование устройств...")
    devices = await BleakScanner.discover(timeout=5)

    target = None
    for d in devices:
        print(f"Найдено: {d.name} [{d.address}]")
        if DEVICE_NAME and DEVICE_NAME in (d.name or ""):
            target = d
            break

    if not target:
        print("❌ Устройство не найдено")
        return

    print(f"✅ Подключаемся к: {target.name} [{target.address}]")

    async with BleakClient(target.address) as client:
        print("🔗 Подключено:", client.is_connected)

        # Подписка на уведомления
        await client.start_notify(UART_TX_CHAR_UUID, handle_rx)

        key_queue = asyncio.Queue()
        asyncio.create_task(read_keys(key_queue))

        print("⌨️ Нажимай клавиши для отправки на BLE")

        while True:
            await asyncio.sleep(0.05)  # маленькая пауза
            if key_queue.empty():
                await client.write_gatt_char(UART_RX_CHAR_UUID, "stop".encode())
            key = await key_queue.get()
            # Отправляем ENTER как '\n'
            msg = '\n' if key == 'enter' else key
            print("➡️ Отправка:", msg)
            await client.write_gatt_char(UART_RX_CHAR_UUID, msg.encode())
            await clear_queue(key_queue)

        await client.stop_notify(UART_TX_CHAR_UUID)

if __name__ == "__main__":
    asyncio.run(run())
