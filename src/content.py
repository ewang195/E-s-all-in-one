import os

print("=== Directory Contents Exporter ===")

while True:
    folder = input("\nEnter the folder path: ").strip().strip('"')

    if os.path.isdir(folder):
        break

    print("Invalid folder. Please try again.")

output_file = os.path.join(folder, "directory_contents.txt")

with open(output_file, "w", encoding="utf-8") as f:
    for root, dirs, files in os.walk(folder):
        f.write(f"{root}\n")

        for d in sorted(dirs):
            f.write(f"    [DIR]  {d}\n")

        for file in sorted(files):
            f.write(f"    [FILE] {file}\n")

        f.write("\n")

print(f"\nDone! Output saved to:\n{output_file}")

input("\nPress Enter to exit...")