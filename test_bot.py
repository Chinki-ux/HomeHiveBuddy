import asyncio
from bot import HomeHiveBuddy

async def main():
    buddy = HomeHiveBuddy("YOUR_TELEGRAM_TOKEN", "ServiceAccountKey.json")
    response = await buddy.enhanced_handle_maintenance_request(
        "There’s a gas smell near the stove and the lights keep flickering."
    )
    print("=== Response ===")
    print(response)

if __name__ == "__main__":
    asyncio.run(main())


