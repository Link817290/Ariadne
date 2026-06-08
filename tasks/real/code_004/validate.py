"""Validator for code_004: KV store with TTL."""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))
from buggy import KVStore

def validate():
    errors = []

    store = KVStore()

    # Basic set/get
    store.set("a", 1)
    if store.get("a") != 1:
        errors.append(f"get('a') should be 1, got {store.get('a')}")

    # Default value
    if store.get("missing", "default") != "default":
        errors.append("missing key should return default")

    # Delete
    if not store.delete("a"):
        errors.append("delete existing key should return True")
    if store.delete("a"):
        errors.append("delete missing key should return False")

    # TTL
    store.set("ttl_key", "value", ttl=1)
    if store.get("ttl_key") != "value":
        errors.append("ttl key should be readable before expiry")
    time.sleep(1.1)
    if store.get("ttl_key") is not None:
        errors.append("ttl key should be None after expiry")

    # ttl=0 should mean "already expired"
    store.set("instant", "gone", ttl=0)
    time.sleep(0.01)
    if store.get("instant") is not None:
        errors.append(f"ttl=0 should expire immediately, got {store.get('instant')}")

    # get_many with None values
    store.set("n", None)
    result = store.get_many(["n", "missing"])
    if "n" not in result:
        errors.append(f"get_many should include key with None value, got {result}")

    # keys() should exclude expired
    store.clear()
    store.set("alive", 1)
    store.set("dead", 2, ttl=0)
    time.sleep(0.01)
    k = store.keys()
    if "dead" in k:
        errors.append(f"keys() should exclude expired, got {k}")
    if "alive" not in k:
        errors.append(f"keys() should include alive, got {k}")

    if errors:
        print("FAIL:", "; ".join(errors))
        return False
    print("PASS")
    return True

if __name__ == "__main__":
    sys.exit(0 if validate() else 1)
