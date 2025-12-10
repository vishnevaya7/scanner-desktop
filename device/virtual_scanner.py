import serial

# Настройка порта (измени, если у тебя другие параметры)
ser = serial.Serial(
    port='COM1',
    baudrate=9600,          # подставь нужную скорость
    parity=serial.PARITY_NONE,
    stopbits=serial.STOPBITS_ONE,
    bytesize=serial.EIGHTBITS,
    timeout=0               # неблокирующее чтение (не обязательно)
)

print("Скрипт запущен. Вводи текст и нажимай Enter — он сразу уйдёт в COM1")
print("Для выхода нажми Ctrl+C\n")

try:
    while True:
        text = input()                  # ждём ввод от пользователя
        if text:                        # на случай, если просто нажали Enter
            # Добавляем перевод строки (многие устройства ждут \r\n или хотя бы \n)
            message = text + "\r\n"
            ser.write(message.encode('utf-8'))
            print(f"→ Отправлено в COM1: {text}")

except KeyboardInterrupt:
    print("\n\nВыход из программы")

finally:
    ser.close()
    print("COM1 закрыт")