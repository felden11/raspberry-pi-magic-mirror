from datetime import datetime
import time

while True:
    print("\033[2J\033[H")

    now = datetime.now()

    print("=" * 60)
    print("                 MAGIC MIRROR")
    print("=" * 60)

    print()
    print(now.strftime("%A, %B %d, %Y"))
    print(now.strftime("%I:%M:%S %p"))

    print()
    print("-" * 60)

    print("🏃 RUNNING")
    print("Last Run: Coming Soon")
    print("Weekly Distance: Coming Soon")

    print()
    print("❤️ RECOVERY")
    print("Sleep: Coming Soon")
    print("HRV: Coming Soon")
    print("Recovery: Coming Soon")

    print()
    print("🌤 WEATHER")
    print("Weather data coming soon...")

    print()
    print("🌐 NETWORK")
    print("Network monitoring coming soon...")

    print()
    print("=" * 60)

    time.sleep(1)
