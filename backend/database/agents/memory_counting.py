from pathlib import Path
import json
import sys

def count_memories_in_file(path: Path):
	try:
		data = json.loads(path.read_text(encoding="utf-8"))
	except Exception as e:
		return None, str(e)

	mem_stream = data.get("memory_stream")
	if mem_stream is None:
		return 0, None

	count = 0
	if isinstance(mem_stream, dict):
		for v in mem_stream.values():
			if isinstance(v, list):
				count += len(v)
	elif isinstance(mem_stream, list):
		count = len(mem_stream)
	else:
		count = 0

	return count, None


def main():
	base = Path(__file__).resolve().parent
	files = sorted(base.glob("*.json"))
	if not files:
		print("No JSON files found in", base)
		return

	total = 0
	for p in files:
		cnt, err = count_memories_in_file(p)
		if err:
			print(f"{p.name}: error reading file: {err}")
			continue
		print(f"{p.name}: {cnt}")
		total += cnt

	print(f"Total memory items: {total}")


if __name__ == '__main__':
	main()

