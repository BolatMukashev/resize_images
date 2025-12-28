#!/usr/bin/env python3
"""
Image Resizer TUI Application
Приложение для изменения размера изображений с выбором формата, ориентации и DPI
"""

import os
from pathlib import Path
from typing import List, Optional

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import (
    Header,
    Footer,
    Button,
    Input,
    Label,
    Select,
    Static,
    DirectoryTree,
)
from textual.binding import Binding
from textual import on

try:
    from PIL import Image
except ImportError:
    print("Ошибка: требуется установить Pillow")
    print("Установите: pip install Pillow --break-system-packages")
    exit(1)


# Размеры форматов в миллиметрах
PAPER_SIZES = {
    "4R": (102, 152),
    "5R": (127, 178),
    "A5": (148, 210),
    "A4": (210, 297),
    "A3": (297, 420),
}


class ImageResizerApp(App):
    """Textual приложение для изменения размера изображений"""

    CSS = """
    Screen {
        background: $surface;
    }

    #main_container {
        height: 100%;
        padding: 0 1;
    }

    #input_section {
        height: auto;
        border: solid $primary;
        padding: 0 1;
        margin-bottom: 1;
    }

    #settings_section {
        height: auto;
        border: solid $secondary;
        padding: 0 1;
        margin-bottom: 1;
    }

    #action_section {
        height: auto;
        padding: 0 1;
    }

    .settings_row {
        height: auto;
        margin: 0;
    }

    .setting_label {
        width: 18;
        content-align: left middle;
    }

    Input {
        width: 1fr;
        margin: 0;
    }

    Select {
        width: 28;
        margin: 0;
    }

    Button {
        margin: 0 1;
    }

    #status {
        margin-top: 1;
        color: $text;
        background: $surface-darken-1;
        padding: 0 1;
        border: solid $accent;
        height: 3;
    }

    .success {
        color: $success;
    }

    .error {
        color: $error;
    }

    .info {
        color: $accent;
    }
    
    Label {
        height: 1;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Выход"),
        Binding("r", "process", "Обработать"),
    ]

    def __init__(self):
        super().__init__()
        self.input_path: Optional[str] = None
        self.paper_size = "A4"
        self.orientation = "horizontal"
        self.dpi = 300

    def compose(self) -> ComposeResult:
        """Создание интерфейса приложения"""
        yield Header()

        with Container(id="main_container"):
            # Секция ввода пути
            with Vertical(id="input_section"):
                yield Label("📁 Путь:")
                yield Input(
                    placeholder="Путь к файлу или папке",
                    id="path_input",
                )

            # Секция настроек
            with Vertical(id="settings_section"):
                # Размер бумаги
                with Horizontal(classes="settings_row"):
                    yield Label("Размер:", classes="setting_label")
                    yield Select(
                        options=[
                            ("4R", "4R"),
                            ("5R", "5R"),
                            ("A5", "A5"),
                            ("A4", "A4"),
                            ("A3", "A3"),
                        ],
                        value="A4",
                        id="size_select",
                    )

                # Ориентация
                with Horizontal(classes="settings_row"):
                    yield Label("Ориентация:", classes="setting_label")
                    yield Select(
                        options=[
                            ("Горизонтально", "horizontal"),
                            ("Вертикально", "vertical"),
                        ],
                        value="horizontal",
                        id="orientation_select",
                    )

                # DPI
                with Horizontal(classes="settings_row"):
                    yield Label("DPI:", classes="setting_label")
                    yield Select(
                        options=[
                            ("150", 150),
                            ("300", 300),
                            ("450", 450),
                            ("600", 600),
                        ],
                        value=300,
                        id="dpi_select",
                    )

            # Секция действий
            with Horizontal(id="action_section"):
                yield Button("🚀 Обработать", variant="primary", id="process_btn")
                yield Button("❌ Очистить", variant="default", id="clear_btn")

            # Статус
            yield Static("Готов к работе", id="status", classes="info")

        yield Footer()

    @on(Input.Changed, "#path_input")
    def update_path(self, event: Input.Changed) -> None:
        """Обновление пути к файлу/папке"""
        # Удаляем кавычки из пути если они есть
        path = event.value.strip()
        if path:
            # Удаляем одинарные и двойные кавычки с начала и конца
            path = path.strip('"').strip("'")
        self.input_path = path

    @on(Select.Changed, "#size_select")
    def update_size(self, event: Select.Changed) -> None:
        """Обновление размера бумаги"""
        self.paper_size = event.value

    @on(Select.Changed, "#orientation_select")
    def update_orientation(self, event: Select.Changed) -> None:
        """Обновление ориентации"""
        self.orientation = event.value

    @on(Select.Changed, "#dpi_select")
    def update_dpi(self, event: Select.Changed) -> None:
        """Обновление DPI"""
        self.dpi = event.value

    @on(Button.Pressed, "#process_btn")
    def action_process(self) -> None:
        """Обработка изображений"""
        self.process_images()

    @on(Button.Pressed, "#clear_btn")
    def clear_form(self) -> None:
        """Очистка формы"""
        path_input = self.query_one("#path_input", Input)
        path_input.value = ""
        self.input_path = None
        self.update_status("Форма очищена", "info")

    def update_status(self, message: str, status_type: str = "info") -> None:
        """Обновление статусной строки"""
        status = self.query_one("#status", Static)
        status.update(message)
        status.remove_class("success", "error", "info")
        status.add_class(status_type)

    def mm_to_pixels(self, mm: float, dpi: int) -> int:
        """Конвертация миллиметров в пиксели"""
        inches = mm / 25.4
        return int(inches * dpi)

    def get_target_size(self) -> tuple:
        """Получение целевого размера в пикселях"""
        width_mm, height_mm = PAPER_SIZES[self.paper_size]

        # Для вертикальной ориентации высота должна быть больше ширины
        # Для горизонтальной - ширина больше высоты
        if self.orientation == "vertical":
            # Вертикально: меньшее значение - ширина, большее - высота
            if width_mm > height_mm:
                width_mm, height_mm = height_mm, width_mm
        else:
            # Горизонтально: большее значение - ширина, меньшее - высота
            if width_mm < height_mm:
                width_mm, height_mm = height_mm, width_mm

        width_px = self.mm_to_pixels(width_mm, self.dpi)
        height_px = self.mm_to_pixels(height_mm, self.dpi)

        return (width_px, height_px)

    def resize_image(self, input_path: str, output_path: str) -> bool:
        """Изменение размера одного изображения"""
        try:
            with Image.open(input_path) as img:
                # Конвертация в RGB если нужно
                if img.mode in ("RGBA", "LA", "P"):
                    background = Image.new("RGB", img.size, (255, 255, 255))
                    if img.mode == "P":
                        img = img.convert("RGBA")
                    background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
                    img = background
                elif img.mode != "RGB":
                    img = img.convert("RGB")

                # Получение целевого размера
                target_width, target_height = self.get_target_size()

                # Изменение размера изображения до точных размеров
                # Используем LANCZOS для высокого качества
                resized_img = img.resize((target_width, target_height), Image.Resampling.LANCZOS)

                # Сохранение с указанным DPI
                resized_img.save(output_path, "JPEG", quality=95, dpi=(self.dpi, self.dpi))

            return True
        except Exception as e:
            self.update_status(f"Ошибка обработки {input_path}: {str(e)}", "error")
            return False

    def get_image_files(self, path: str) -> List[str]:
        """Получение списка файлов изображений"""
        supported_formats = (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp")
        image_files = []

        path_obj = Path(path)

        if path_obj.is_file():
            if path_obj.suffix.lower() in supported_formats:
                image_files.append(str(path_obj))
        elif path_obj.is_dir():
            for file in path_obj.iterdir():
                if file.is_file() and file.suffix.lower() in supported_formats:
                    image_files.append(str(file))

        return image_files

    def process_images(self) -> None:
        """Основная функция обработки изображений"""
        if not self.input_path:
            self.update_status("❌ Укажите путь к изображению или папке", "error")
            return

        # Удаляем кавычки из пути и обрабатываем Windows пути
        clean_path = self.input_path.strip().strip('"').strip("'")
        input_path = Path(clean_path).expanduser()

        if not input_path.exists():
            self.update_status(f"❌ Путь не существует: {input_path}", "error")
            return

        self.update_status("⏳ Поиск изображений...", "info")

        # Получение списка изображений
        image_files = self.get_image_files(str(input_path))

        if not image_files:
            self.update_status("❌ Не найдено изображений для обработки", "error")
            return

        # Создание папки для результатов
        if input_path.is_file():
            output_dir = input_path.parent / "resized"
        else:
            output_dir = input_path / "resized"

        output_dir.mkdir(exist_ok=True)

        # Обработка изображений
        success_count = 0
        total_count = len(image_files)

        for i, img_path in enumerate(image_files, 1):
            self.update_status(
                f"⏳ Обработка {i}/{total_count}: {Path(img_path).name}",
                "info"
            )

            output_filename = f"{Path(img_path).stem}_{self.paper_size}_{self.orientation}_{self.dpi}dpi.jpg"
            output_path = output_dir / output_filename

            if self.resize_image(img_path, str(output_path)):
                success_count += 1

        # Итоговое сообщение
        if success_count == total_count:
            self.update_status(
                f"✅ Успешно обработано {success_count}/{total_count} изображений. "
                f"Результаты в папке: {output_dir}",
                "success"
            )
        else:
            self.update_status(
                f"⚠️  Обработано {success_count}/{total_count} изображений. "
                f"Результаты в папке: {output_dir}",
                "error"
            )


def main():
    """Запуск приложения"""
    app = ImageResizerApp()
    app.run()


if __name__ == "__main__":
    main()