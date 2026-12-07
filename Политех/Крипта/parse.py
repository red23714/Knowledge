import re
from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    EasyOcrOptions,
    ThreadedPdfPipelineOptions,
)
from docling.document_converter import DocumentConverter, PdfFormatOption

PDF_PATH = "Makhovenko_E_B_Teoretiko_chislovye_metody_v_kriptografii_2006.pdf"
OUTPUT_MD = "Makhovenko_Crypto_Clean.md"

# 1. Настройка пайплайна под RTX 4060 Ti
pipeline_options = ThreadedPdfPipelineOptions(
    accelerator_options=AcceleratorOptions(
        device=AcceleratorDevice.CUDA,
    ),
    ocr_batch_size=8,      # Оптимально для 8–16 ГБ VRAM на 4060 Ti
    layout_batch_size=16,
    table_batch_size=4,
)

pipeline_options.do_ocr = True
pipeline_options.ocr_options = EasyOcrOptions(
    lang=["ru", "en"],
    force_full_page_ocr=True,  # Игнорируем кривой встроенный текстовый слой PDF
    use_gpu=True,
)
pipeline_options.do_formula_enrichment = True  # Конвертация формул в LaTeX
pipeline_options.do_table_structure = True     # Распознавание таблиц трассировки алгоритмов

converter = DocumentConverter(
    format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
    }
)

# Пропускаем первые 5 страниц (обложка, выходные данные, введение)
result = converter.convert(PDF_PATH, page_range=(6, 320))
raw_md = result.document.export_to_markdown()


# 2. Фильтрация упражнений, литературы и форматирование для человека
def clean_and_format_markdown(text: str) -> str:
    lines = text.splitlines()
    cleaned_lines = []
    skip_until_next_chapter = False

    # Паттерны для блоков, которые нужно выделить
    block_keywords = (
        r"Определение\s+\d+\.\d+\.?",
        r"Теорема\s+\d+\.\d+(?:\s*\([^)]+\))?\.?",
        r"Лемма\s+\d+\.\d+\.?",
        r"Алгоритм\s+\d+\.\d+\.?",
        r"Пример\s+\d+\.\d+\.?",
        r"Доказательство(?:\s*\[\d+\])?\.?",
        r"Замечание\.?",
    )
    block_re = re.compile(rf"^(?:#+\s*)?({'|'.join(block_keywords)})\s*(.*)$")

    for line in lines:
        stripped = line.strip()
        # Убираем markdown-решетки для проверки сути строки
        plain = re.sub(r"^#+\s*", "", stripped).strip()

        # Начало новой главы — снимаем режим пропуска (если он был включен на упражнениях)
        if re.match(r"^ГЛАВА\s+\d+", plain, re.IGNORECASE):
            skip_until_next_chapter = False
            cleaned_lines.append(f"\n---\n\n# {plain.capitalize()}\n")
            continue

        # Если начались «Упражнения к главе» или «Литература к главе» — пропускаем всё до следующей главы
        if re.match(r"^(Упражнения|Литература)\s+к\s+главе\s+\d+", plain, re.IGNORECASE):
            skip_until_next_chapter = True
            continue

        if skip_until_next_chapter:
            continue

        # Пропускаем одиночные упражнения внутри параграфов («Упражнение. Доказать...»)
        if re.match(r"^Упражнение\.", plain):
            continue

        # Оформляем подглавы (например, «1.1. Делимость...» и «1.3.1. Алгоритм Евклида»)
        if re.match(r"^\d+\.\d+\.\d+\s+[А-ЯA-Z]", plain):
            cleaned_lines.append(f"\n### {plain}\n")
            continue
        if re.match(r"^\d+\.\d+\.\s+[А-ЯA-Z]", plain):
            cleaned_lines.append(f"\n## {plain}\n")
            continue

        # Оформляем определения, теоремы, алгоритмы и примеры в читаемые блоки
        match = block_re.match(stripped)
        if match:
            header, rest = match.group(1), match.group(2)
            if header.startswith("Доказательство"):
                cleaned_lines.append(f"\n> *{header}* {rest}")
            elif header.startswith("Пример"):
                cleaned_lines.append(f"\n**{header}** {rest}")
            else:
                # Определения, Теоремы, Леммы, Алгоритмы выделяем цитатой-карточкой
                cleaned_lines.append(f"\n> **{header}** {rest}")
            continue

        # Убираем символ конца доказательства (пустой квадратик □), если он остался висеть отдельно
        if plain in ("□", "П", "Π"):
            continue

        cleaned_lines.append(line)

    # Убираем лишние пустые строки (больше двух подряд)
    output = "\n".join(cleaned_lines)
    output = re.sub(r"\n{3,}", "\n\n", output)
    return output.strip() + "\n"


formatted_md = clean_and_format_markdown(raw_md)

with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(formatted_md)

print(f"Готово! Результат сохранён в {OUTPUT_MD}")
