"""Helper script to create test files with various encodings and line endings."""
import os

files_dir = os.path.join(os.path.dirname(__file__), "files")
os.makedirs(files_dir, exist_ok=True)

# File 1: Windows line endings (\r\n), UTF-8
with open(os.path.join(files_dir, "windows_endings.txt"), "wb") as f:
    f.write("First line of text.\r\nSecond line with some data.\r\nThird line: numbers 12345.\r\nFourth line: special chars @#$%.\r\nFifth and final line.\r\n".encode("utf-8"))

# File 2: Unix line endings (\n), UTF-8 - already correct
with open(os.path.join(files_dir, "unix_endings.txt"), "wb") as f:
    f.write("This file already has correct line endings.\nLine two of the file.\nLine three with data: abc123.\nLine four is here.\n".encode("utf-8"))

# File 3: Old Mac line endings (\r only)
with open(os.path.join(files_dir, "old_mac_endings.txt"), "wb") as f:
    f.write("Old Mac style line endings here.\rSecond line of old mac file.\rThird line: testing CR only.\rFourth line ends the file.\r".encode("utf-8"))

# File 4: Latin-1 (ISO-8859-1) encoding with \r\n
with open(os.path.join(files_dir, "latin1_encoded.txt"), "wb") as f:
    content = "Caf\u00e9 menu for today.\r\nPre\u00e7o especial: \u20ac10.\r\nNa\u00efve approach to encoding.\r\nR\u00e9sum\u00e9 of the project.\r\n"
    f.write(content.encode("latin-1"))

# File 5: UTF-8 with BOM and \r\n
with open(os.path.join(files_dir, "bom_file.txt"), "wb") as f:
    bom = b"\xef\xbb\xbf"
    content = "This file has a UTF-8 BOM marker.\r\nIt should be removed during normalization.\r\nLine three of BOM file.\r\n"
    f.write(bom + content.encode("utf-8"))

# File 6: Mixed line endings in one file
with open(os.path.join(files_dir, "mixed_endings.txt"), "wb") as f:
    f.write("Line one with windows ending.\r\nLine two with unix ending.\nLine three with old mac ending.\rLine four with windows again.\r\nLine five with unix.\n".encode("utf-8"))

print("Test files created successfully.")
