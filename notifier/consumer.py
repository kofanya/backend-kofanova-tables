import json
import os
import time
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
BROKER_CHANNEL = os.getenv("BROKER_CHANNEL", "reservations.events")


def main():
    while True:
        try:
            client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
            pubsub = client.pubsub()
            pubsub.subscribe(BROKER_CHANNEL)
            print(f"[notifier] subscribed to {BROKER_CHANNEL}", flush=True)

            for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                raw = message.get("data", "")
                try:
                    payload = json.loads(raw)
                except (TypeError, json.JSONDecodeError):
                    print(f"[notifier] raw_event={raw}", flush=True)
                    continue

                print(
                    f"[notifier] event={payload.get('event', 'reservation.created')} "
                    f"reservation_id={payload.get('reservation_id')} "
                    f"guest_name={payload.get('guest_name')}",
                    flush=True,
                )
        except Exception as exc:
            print(f"[notifier] reconnect after error: {exc}", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    main()
