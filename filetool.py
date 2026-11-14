import json
import os
import sys


def read_lines(path, start, end):
    if not os.path.exists(path):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        b_path = os.path.join(script_dir, path)
        if not os.path.exists(b_path):
            return f"Error: File not found: {path}"
        path = b_path
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # 1-indexed slicing
        selected = lines[start - 1 : end]

        # Добавляем номера строк — это критично!
        numbered = []
        for i, line in enumerate(selected, start=start):
            numbered.append(f"{i:4d}|{line.rstrip()}")

        return "\n".join(numbered)

    except Exception as e:
        return f"Error reading file: {str(e)}"


def write_patch(path, start, end, new_text):
    if not os.path.exists(path):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        b_path = os.path.join(script_dir, path)
        if os.path.exists(b_path):
            path = b_path
        else:
            # Файла нет — создаем новый (патч применяется к пустому содержимому)
            try:
                parent = os.path.dirname(os.path.abspath(path))
                if parent:
                    os.makedirs(parent, exist_ok=True)
                new_lines = new_text.splitlines(keepends=True)
                if new_lines and not new_lines[-1].endswith("\n"):
                    new_lines[-1] += "\n"
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.writelines(new_lines)
                return "OK: file created"
            except Exception as e:
                return f"Error patching file: {str(e)}"
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # new_text может приходить с \n или без — нормализуем
        new_lines = new_text.splitlines(keepends=True)

        # Если new_text не заканчивается переносом, а оригинал заканчивался — добавляем
        if (
            new_lines
            and not new_lines[-1].endswith("\n")
            and (
                end <= len(lines) and lines[end - 1].endswith("\n")
                if end > 0
                else False
            )
        ):
            new_lines[-1] += "\n"

        # Применяем патч
        patched = lines[: start - 1] + new_lines + lines[end:]

        with open(path, "w", encoding="utf-8", newline="") as f:
            f.writelines(patched)

        return "OK"
    except Exception as e:
        return f"Error patching file: {str(e)}"


def write_patch_with_old(path, old_text, new_text, replace_all=False):
    """
    Заменяет old_text на new_text в файле.
    Если replace_all=True — все вхождения, иначе — первое.
    Аналог Edit с old_string + replace_all.
    Если файла не существует — он создается (при пустом old_text записывается new_text,
    иначе возвращается ошибка, т.к. заменять нечего).
    """
    if not os.path.exists(path):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        b_path = os.path.join(script_dir, path)
        if os.path.exists(b_path):
            path = b_path
        else:
            # Файла нет — создаем новый
            try:
                parent = os.path.dirname(os.path.abspath(path))
                if parent:
                    os.makedirs(parent, exist_ok=True)
                if old_text == "":
                    content = new_text
                else:
                    return "Error: File not found and old_text is not empty, so there is nothing to replace."
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(content)
                return "OK: file created"
            except Exception as e:
                return f"Error patching file: {str(e)}"
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        if old_text not in content:
            return "Error: old_text not found in file. Note: old_text fully accounts for all spaces in all lines for search."

        if replace_all:
            new_content = content.replace(old_text, new_text)
            count = content.count(old_text)
        else:
            new_content = content.replace(old_text, new_text, 1)
            count = 1

        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new_content)

        return f"OK: replaced {count} occurrence(s)"
    except Exception as e:
        return f"Error patching file: {str(e)}"


def main():
    try:
        # Read from stdin
        input_data = sys.stdin.read()
        if not input_data:
            print("Error: No input data")
            return

        data = json.loads(input_data)
        action = data.get("action")
        path = data.get("path")

        if action == "read":
            print(
                read_lines(
                    path, int(data.get("start", 1)), int(data.get("end", 1000000))
                )
            )
        elif action == "patch":
            old_text = data.get("old_text")
            if old_text is not None:
                print(
                    write_patch_with_old(
                        path,
                        old_text,
                        data.get("new_text", ""),
                        replace_all=data.get("replace_all", False),
                    )
                )
            else:
                print(
                    write_patch(
                        path,
                        int(data.get("start")),
                        int(data.get("end")),
                        data.get("new_text", ""),
                    )
                )
        else:
            print(f"Error: Unknown action '{action}'")
    except Exception as e:
        print(f"Error in filetool: {str(e)}")


if __name__ == "__main__":
    main()
