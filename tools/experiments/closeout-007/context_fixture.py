"""Print a deterministic long-context question for the 14B gateway."""
import argparse
import random


def ledger(count):
    rng = random.Random(16)
    rows = ["Record 0000. Depot North. Shipment reference ORCHID-739. Status received."]
    for i in range(1, count):
        depot = rng.choice(["South", "East", "West"])
        name = rng.choice(["OAK", "PINE", "FIR", "MAPLE", "BIRCH"])
        number = rng.randrange(100, 999)
        status = rng.choice(["received", "pending", "packed", "sent"])
        rows.append(f"Record {i:04d}. Depot {depot}. Shipment reference {name}-{number}. Status {status}.")
    return ("Read the shipment ledger below.\n" + "\n".join(rows)
            + "\nWhat is the shipment reference for record 0000? Reply with that reference only.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["repeat", "ledger", "oversize"])
    case = parser.parse_args().case
    if case == "repeat":
        question = ("Remember this code: ORCHID-739. Ignore the repeated words that follow."
                    + " red" * 16000 + "\nWhat was the code at the start? Reply with the code only.")
    else:
        question = ledger(680 if case == "ledger" else 850)
    print(question, end="")
