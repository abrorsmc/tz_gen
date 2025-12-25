"""
AI Document Generator - Правильная работа с Word документами
Две AI модели: Анализ структуры + Генерация контента
"""

import os
import re
import json
import uuid
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
import requests

# python-docx для работы с Word
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

# Модуль проверки качества (опционально)
try:
    from quality_checker import improve_text_quality, validate_document_quality
    QUALITY_CHECKER_AVAILABLE = True
    print("✅ Модуль проверки качества загружен")
except ImportError:
    QUALITY_CHECKER_AVAILABLE = False
    print("⚠️  Модуль проверки качества не найден (работает без него)")
    
    # Заглушки если модуль не найден
    def improve_text_quality(text, project_title, project_description):
        return text
    
    def validate_document_quality(paragraphs, project_title, project_description):
        return {
            'score': 8.0,
            'total_issues': 0,
            'problematic_paragraphs': 0,
            'duplicates': 0,
            'details': []
        }

# Модуль определения языка
try:
    from language_detector import detect_language, get_language_name, get_language_instructions, adapt_prompt_to_language
    LANGUAGE_DETECTOR_AVAILABLE = True
    print("✅ Модуль определения языка загружен")
except ImportError:
    LANGUAGE_DETECTOR_AVAILABLE = False
    print("⚠️  Модуль определения языка не найден (работает без него)")
    
    # Заглушки
    def detect_language(text):
        return 'russian'
    
    def get_language_name(lang):
        return 'Русский'
    
    def get_language_instructions(lang):
        return {
            'system': 'Ты - профессиональный технический писатель.',
            'language_note': 'Пиши профессионально.',
            'example_words': 'система, данные'
        }
    
    def adapt_prompt_to_language(prompt, lang, title, desc):
        return prompt

# Модуль управления шаблонами
try:
    from template_manager import TemplateManager
    TEMPLATE_MANAGER_AVAILABLE = True
    print("✅ Модуль управления шаблонами загружен")
except ImportError:
    TEMPLATE_MANAGER_AVAILABLE = False
    print("⚠️  Модуль управления шаблонами не найден (работает без него)")

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'outputs'
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)

# Инициализация Template Manager
if TEMPLATE_MANAGER_AVAILABLE:
    template_manager = TemplateManager('saved_templates')
    print("✅ Template Manager инициализирован")
else:
    template_manager = None


class OllamaClient:
    """Клиент для Ollama API"""
    
    def __init__(self, model="gpt-oss:latest", base_url="http://localhost:11434"):
        self.model = model
        self.base_url = base_url
    
    def is_available(self):
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            return response.status_code == 200
        except:
            return False
    
    def generate(self, prompt, system_prompt="", temperature=0.7):
        """Генерация текста"""
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "system": system_prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_predict": 2000,
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=180
            )
            
            if response.status_code == 200:
                return response.json().get('response', '')
            return ""
        except Exception as e:
            print(f"Ошибка генерации: {e}")
            return ""


def is_heading(paragraph):
    """Проверка является ли параграф заголовком"""
    # Проверка стиля
    if paragraph.style.name.startswith('Heading'):
        return True
    
    # Проверка на нумерацию типа 1., 1.1., 1.1.1.
    text = paragraph.text.strip()
    if re.match(r'^\d+(\.\d+)*\.?\s+', text):
        return True
    
    # Проверка на жирный текст в начале
    if paragraph.runs and paragraph.runs[0].bold and len(text) < 200:
        return True
    
    return False


def get_heading_level(paragraph):
    """Определить уровень заголовка"""
    text = paragraph.text.strip()
    
    # По стилю
    if paragraph.style.name.startswith('Heading'):
        try:
            return int(paragraph.style.name.replace('Heading', '').strip())
        except:
            pass
    
    # По нумерации
    match = re.match(r'^(\d+(?:\.\d+)*)', text)
    if match:
        return match.group(1).count('.') + 1
    
    return 1


def analyze_document(doc_path, ollama):
    """
    AI МОДЕЛЬ 1: Анализ структуры документа
    Работает с ЛЮБЫМИ документами: со структурой и без
    """
    print("\n=== AI МОДЕЛЬ 1: АНАЛИЗ СТРУКТУРЫ ===")
    
    doc = Document(doc_path)
    structure = []
    current_section = None
    
    # Подсчёт заголовков
    total_headings = sum(1 for p in doc.paragraphs if is_heading(p) and p.text.strip())
    
    print(f"Обнаружено заголовков: {total_headings}")
    
    # РЕЖИМ 1: Документ СО СТРУКТУРОЙ (есть заголовки)
    if total_headings > 0:
        print("📋 Режим: Документ со структурой")
        
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            
            if is_heading(para):
                # Сохранить предыдущую секцию
                if current_section:
                    structure.append(current_section)
                
                # Начать новую секцию
                level = get_heading_level(para)
                print(f"Найден заголовок уровня {level}: {text[:60]}...")
                
                current_section = {
                    'type': 'section',
                    'heading': text,
                    'level': level,
                    'paragraphs': [],
                    'tables': []
                }
            elif current_section:
                # Добавить параграф в текущую секцию
                current_section['paragraphs'].append(text)
        
        # Сохранить последнюю секцию
        if current_section:
            structure.append(current_section)
    
    # РЕЖИМ 2: Документ БЕЗ СТРУКТУРЫ (нет заголовков)
    else:
        print("📄 Режим: Простой документ без заголовков")
        print("Делим на логические блоки по 3-5 параграфов")
        
        all_paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        
        # Делим на блоки по 3-5 параграфов
        block_size = 4
        for i in range(0, len(all_paragraphs), block_size):
            block_paras = all_paragraphs[i:i+block_size]
            
            # Первый параграф блока как "заголовок"
            if block_paras:
                heading = block_paras[0][:50] + "..." if len(block_paras[0]) > 50 else block_paras[0]
                
                print(f"Блок {i//block_size + 1}: {heading}")
                
                structure.append({
                    'type': 'section',
                    'heading': f"Блок {i//block_size + 1}",
                    'level': 1,
                    'paragraphs': block_paras,
                    'tables': []
                })
    
    # Таблицы (независимо от режима)
    if len(doc.tables) > 0:
        print(f"\n📊 Найдено таблиц: {len(doc.tables)}")
        
        for table_idx, table in enumerate(doc.tables):
            print(f"Таблица {table_idx + 1}: {len(table.rows)} строк")
            
            table_data = []
            for row in table.rows:
                row_data = [cell.text.strip() for cell in row.cells]
                table_data.append(row_data)
            
            # Добавить таблицу в последнюю секцию
            if structure and structure[-1]['type'] == 'section':
                structure[-1]['tables'].append({
                    'rows': len(table.rows),
                    'cols': len(table.columns),
                    'data': table_data
                })
    else:
        print("📊 Таблиц не обнаружено")
    
    # Создать резюме с AI (только если секций не слишком много)
    if len(structure) <= 50:
        print("\n=== СОЗДАНИЕ РЕЗЮМЕ С AI ===")
        for section in structure:
            if section['type'] == 'section':
                content_text = '\n'.join(section['paragraphs'][:5])
                
                summary_prompt = f"""Проанализируй эту часть документа и создай КРАТКОЕ резюме (2-3 предложения) на РУССКОМ языке.

Контент:
{content_text[:1000]}

Напиши НА РУССКОМ языке краткое резюме - о чём этот фрагмент?"""

                system = "Ты - эксперт по анализу документов. Отвечай ТОЛЬКО на русском языке. Будь кратким и точным."
                
                summary = ollama.generate(summary_prompt, system, temperature=0.5)
                section['summary'] = summary.strip()
                
                print(f"✓ Резюме для '{section['heading'][:40]}': {summary[:80]}...")
    else:
        print(f"\n⚠️ Секций слишком много ({len(structure)}), пропускаем создание резюме")
        for section in structure:
            section['summary'] = "Раздел документа"
    
    return structure, doc


def generate_new_content(structure, doc_title, doc_description, ollama):
    """
    AI МОДЕЛЬ 2: Генерация нового контента
    Читает резюме от Модели 1 и генерирует новый текст
    НОВОЕ: Автоопределение языка по промпту пользователя
    """
    print("\n=== AI МОДЕЛЬ 2: ГЕНЕРАЦИЯ КОНТЕНТА ===")
    
    # АВТООПРЕДЕЛЕНИЕ ЯЗЫКА по промпту пользователя
    target_language = detect_language(doc_description)
    language_name = get_language_name(target_language)
    
    print(f"🌐 Определён язык промпта: {language_name}")
    print(f"   Генерация будет на языке: {language_name}")
    
    # Получить инструкции для выбранного языка
    lang_instructions = get_language_instructions(target_language)
    
    # Проверяем нужен ли перевод заголовков
    translate_mode = any(word in doc_description.lower() for word in [
        'перевести', 'translate', 'на русский', 'to russian', 'tarjima'
    ])
    
    if translate_mode:
        print("🌐 РЕЖИМ ПЕРЕВОДА АКТИВИРОВАН: Заголовки будут переведены")
    
    new_content = {}
    
    for section in structure:
        if section['type'] != 'section':
            continue
        
        heading = section['heading']
        level = section['level']
        summary = section.get('summary', '')
        para_count = len(section['paragraphs'])
        
        # НОВОЕ: Перевод заголовка если режим перевода активен
        original_heading = heading
        if translate_mode:
            # Проверяем есть ли кириллица
            has_cyrillic = any(c in 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ' for c in heading)
            
            # Если заголовок НЕ на русском - переводим
            if not has_cyrillic and len(heading) > 3:
                translate_prompt = f"""Переведи этот заголовок на русский язык:

"{heading}"

Правила:
- Только перевод, без пояснений
- Сохрани стиль (заглавные буквы, точки)
- Если есть номер (1., 2.1 и тд) - сохрани его
- Ответ: ТОЛЬКО переведённый заголовок

Перевод:"""

                translated = ollama.generate(translate_prompt, "Ты - переводчик. Переводи точно и кратко.", temperature=0.3)
                heading = translated.strip()
                
                # Убираем лишние кавычки и переносы
                heading = heading.replace('"', '').replace("'", "").strip()
                
                print(f"  📝 Переведён заголовок: '{original_heading[:40]}' → '{heading[:40]}'")
        
        # ЕСЛИ в секции нет параграфов - СГЕНЕРИРОВАТЬ хотя бы 1-2 параграфа
        # (чтобы секция не была пустой)
        if para_count == 0:
            print(f"\nСекция '{heading[:50]}...' - БЫЛА БЕЗ параграфов, генерируем 1-2")
            para_count = 2  # Генерируем 2 параграфа для пустых секций
        
        # ГЕНЕРИРУЕМ СТОЛЬКО ЖЕ ПАРАГРАФОВ СКОЛЬКО БЫЛО В ОРИГИНАЛЕ
        # Не ограничиваем количество!
        original_para_count = para_count
        
        print(f"\nГенерация для секции: {heading[:50]}... ({original_para_count} параграфов)")
        
        # Для простых документов (без заголовков) - особая обработка
        is_simple_doc = heading.startswith('Блок ')
        
        # ГЕНЕРИРУЕМ СТОЛЬКО ЖЕ ПАРАГРАФОВ СКОЛЬКО БЫЛО В ОРИГИНАЛЕ
        # НЕ ОГРАНИЧИВАЕМ количество - сохраняем объём!
        # original_para_count = para_count  # УЖЕ установлено выше
        
        # Генерация параграфов с учётом языка
        if is_simple_doc:
            # Для простых документов
            base_prompt = f"""Перепиши этот текст для нового проекта.

НОВЫЙ ПРОЕКТ:
Название: {doc_title}
Описание: {doc_description}

ОРИГИНАЛЬНЫЙ ТЕКСТ:
{summary}

ЗАДАЧА:
Напиши {original_para_count} параграфов о проекте "{doc_title}".
- Каждый параграф 2-3 предложения
- Соответствует описанию проекта

Напиши ТОЛЬКО текст, разделяя параграфы двойным переносом."""
        
            # Адаптировать под язык
            generation_prompt = adapt_prompt_to_language(base_prompt, target_language, doc_title, doc_description)
            system = lang_instructions['system']
            
        else:
            # Для структурированных документов
            base_prompt = f"""Ты пишешь техническую документацию.

НОВЫЙ ДОКУМЕНТ:
Название: {doc_title}
Описание: {doc_description}

СЕКЦИЯ ДЛЯ НАПИСАНИЯ:
Заголовок: {heading}
Уровень: {level}

ЧТО БЫЛО В ОРИГИНАЛЕ (для справки):
{summary}

КРИТИЧЕСКИ ВАЖНО:
- Напиши РОВНО {original_para_count} параграфов
- ОБЯЗАТЕЛЬНО {original_para_count} штук, НИ БОЛЬШЕ НИ МЕНЬШЕ!
- Каждый параграф: 2-3 предложения
- Профессиональный технический стиль
- Соответствует теме: "{doc_title}"

ФОРМАТ ОТВЕТА:
Параграф 1

Параграф 2

Параграф 3

(и так далее до {original_para_count})

Напиши ТОЛЬКО текст параграфов, разделяя их двойным переносом.
БЕЗ заголовков, БЕЗ нумерации, ТОЛЬКО текст.
ОБЯЗАТЕЛЬНО {original_para_count} параграфов!"""

            # Адаптировать под язык
            generation_prompt = adapt_prompt_to_language(base_prompt, target_language, doc_title, doc_description)
            system = lang_instructions['system'] + "\n" + lang_instructions['language_note']
        
        content = ollama.generate(generation_prompt, system, temperature=0.6)
        
        # Разделить на параграфы
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        
        # ВАЖНО: Брать РОВНО столько сколько нужно
        paragraphs = paragraphs[:original_para_count]
        
        # ПРОВЕРКА: Если параграфов меньше чем нужно - дополнить!
        if len(paragraphs) < original_para_count:
            missing_count = original_para_count - len(paragraphs)
            print(f"  ⚠️  Не хватает {missing_count} параграфов, дополняем...")
            
            # Генерируем недостающие параграфы
            for i in range(missing_count):
                additional_prompt = f"""Напиши ещё 1 параграф на тему: {heading}

Проект: {doc_title}
Описание: {doc_description}

Напиши 1 короткий параграф (2-3 предложения).
ТОЛЬКО текст, без заголовков."""
                
                additional = ollama.generate(additional_prompt, system, temperature=0.7)
                additional_text = additional.strip().split('\n\n')[0].strip()
                
                if additional_text:
                    paragraphs.append(additional_text)
                    print(f"    ✓ Добавлен параграф {len(paragraphs)}")
        
        # НОВОЕ: Улучшение качества каждого параграфа (если модуль доступен)
        if QUALITY_CHECKER_AVAILABLE:
            improved_paragraphs = []
            for para in paragraphs:
                improved = improve_text_quality(para, doc_title, doc_description)
                improved_paragraphs.append(improved)
            
            paragraphs = improved_paragraphs
        
        # Если параграфов мало, НЕ дублировать - оставить как есть
        # Лучше меньше чем больше!
        
        # ТАБЛИЦЫ: Генерировать данные на основе промпта, но сохранять структуру
        tables = []
        for table_idx, table_info in enumerate(section.get('tables', [])):
            rows = table_info['rows']
            cols = table_info['cols']
            original_data = table_info['data']
            
            # ЕСЛИ таблица маленькая (<=3 строки) - оставляем оригинал
            if rows <= 3:
                tables.append(original_data)
                print(f"  Таблица {table_idx+1}: оставляем оригинал ({rows}x{cols})")
                continue
            
            # Берём заголовки из оригинала
            headers = original_data[0] if original_data and len(original_data) > 0 else []
            
            # Анализируем что это за таблица по заголовкам
            headers_text = ' '.join(str(h).lower() for h in headers)
            
            # Определяем тип таблицы и даём специальные инструкции
            table_type_hint = ""
            
            if any(word in headers_text for word in ['т/р', 'номер', '№', 'п/п']):
                table_type_hint = """
Это пронумерованная таблица. Используй:
- Номера по порядку: 1, 2, 3...
- Короткие названия/термины
- Краткие описания (3-5 слов)"""
            
            elif any(word in headers_text for word in ['сокращен', 'условие', 'термин', 'определение']):
                table_type_hint = f"""
Это таблица терминов и определений для проекта {doc_title}.
Используй:
- Сокращения: СВА (система видеоаналитики), АИ (искусственный интеллект), БД (база данных)
- Определения на русском: краткие, 5-7 слов максимум
- Термины из области: {doc_description[:200]}"""
            
            elif any(word in headers_text for word in ['модуль', 'компонент', 'функция']):
                table_type_hint = f"""
Это таблица модулей/компонентов системы {doc_title}.
Используй:
- Названия модулей: конкретные, связанные с проектом
- Функции: краткие описания (3-5 слов)
- Технологии: реальные названия (Python, FastAPI, PostgreSQL)"""
            
            elif any(word in headers_text for word in ['характеристик', 'параметр', 'значение']):
                table_type_hint = """
Это таблица характеристик. Используй:
- Конкретные числа и единицы измерения
- Диапазоны: "10-100", "> 95%", "< 2 сек"
- Технические параметры"""
            
            elif any(word in headers_text for word in ['этап', 'фаза', 'стадия', 'срок']):
                table_type_hint = """
Это таблица этапов/сроков. Используй:
- Названия этапов: кратко
- Сроки: "1-2 месяца", "Q1 2025"
- Результаты: конкретные"""
            
            else:
                table_type_hint = f"""
Таблица для проекта {doc_title}.
Используй короткие конкретные данные (3-5 слов)."""
            
            print(f"  Генерация таблицы {table_idx+1}: {rows}x{cols}...")
            
            # УМНАЯ ГЕНЕРАЦИЯ в зависимости от типа таблицы
            table_prompt = f"""Создай КОРОТКИЕ данные для таблицы на русском языке.

ПРОЕКТ: {doc_title}
ОПИСАНИЕ: {doc_description}

ТАБЛИЦА:
Заголовки: {' | '.join(str(h) for h in headers)}
Количество строк данных: {rows - 1}

{table_type_hint}

ВАЖНЫЕ ПРАВИЛА:
1. Данные КОРОТКИЕ - максимум 3-5 слов в ячейке
2. Данные конкретные и реалистичные
3. Соответствуют проекту "{doc_title}"
4. На русском языке
5. НЕ дублируй заголовки в данных!
6. Используй профессиональные термины из описания проекта

ФОРМАТ ОТВЕТА - строки через перенос, ячейки через " | ":
{' | '.join(str(h) for h in headers)}
данные1 | данные2 | данные3
данные4 | данные5 | данные6

Начни с заголовков, потом {rows-1} строк данных.
ТОЛЬКО таблица, БЕЗ лишнего текста!"""

            system = f"""Ты создаёшь таблицы для технической документации.

КРИТИЧЕСКИ ВАЖНО:
- Данные КОРОТКИЕ (3-5 слов максимум в ячейке)
- НЕ пиши длинные описания в ячейках
- Используй конкретные термины
- Всё на русском языке
- Реалистичные данные для проекта "{doc_title}"

Примеры ХОРОШИХ данных:
✅ "YOLOv8 для детекции"
✅ "PostgreSQL 15.2"
✅ "< 2 секунды"
✅ "95% точность"

Примеры ПЛОХИХ данных:
❌ "Это система, организованная для управления данными и обработки информации в реальном времени"
❌ "Пользователь2"
❌ "Аэрокосмический мониторинг"
"""
            
            table_text = ollama.generate(table_prompt, system, temperature=0.4)
            
            # Парсинг таблицы
            table_rows = []
            for line in table_text.strip().split('\n'):
                line = line.strip()
                if '|' in line:
                    row = [cell.strip() for cell in line.split('|')]
                    # Только строки с правильным количеством колонок
                    if len(row) == cols:
                        # Проверка что данные короткие
                        valid = True
                        for cell in row:
                            # Ячейка не должна быть длиннее 100 символов
                            if len(cell) > 100:
                                valid = False
                                break
                        
                        if valid:
                            table_rows.append(row)
            
            # Убрать дублирующиеся заголовки из данных
            if len(table_rows) > 1:
                # Проверить что вторая строка не дублирует первую
                if table_rows[0] == table_rows[1]:
                    table_rows.pop(1)
            
            # Обрезаем или дополняем до нужного количества строк
            if len(table_rows) > rows:
                table_rows = table_rows[:rows]
            elif len(table_rows) >= 2 and len(table_rows) < rows:
                # Генерируем дополнительные строки на основе последней
                last_row = table_rows[-1]
                while len(table_rows) < rows:
                    # Немного варьируем данные
                    new_row = []
                    for cell in last_row:
                        # Добавляем небольшую вариацию
                        if cell.replace('.', '').replace(',', '').isdigit():
                            # Для чисел - изменяем значение
                            try:
                                num = float(cell.replace(',', '.'))
                                new_val = num * 1.1
                                new_row.append(f"{new_val:.1f}")
                            except:
                                new_row.append(cell)
                        else:
                            new_row.append(cell)
                    
                    table_rows.append(new_row)
            
            # Если таблица пустая или сломана - используем оригинал
            if len(table_rows) < 2:  # Минимум заголовок + 1 строка
                table_rows = original_data
                print(f"    Используем оригинал (не удалось сгенерировать)")
            else:
                # Проверка на длинные ячейки
                has_long_cells = False
                for row in table_rows[1:]:  # Пропускаем заголовок
                    for cell in row:
                        if len(cell) > 80:
                            has_long_cells = True
                            break
                    if has_long_cells:
                        break
                
                if has_long_cells:
                    # Обрезаем длинные ячейки
                    for row_idx in range(1, len(table_rows)):
                        for col_idx in range(len(table_rows[row_idx])):
                            cell = table_rows[row_idx][col_idx]
                            if len(cell) > 80:
                                # Берём первые 5 слов
                                words = cell.split()[:5]
                                table_rows[row_idx][col_idx] = ' '.join(words)
                    
                    print(f"    Обрезаны длинные ячейки")
                
                print(f"    Сгенерировано {len(table_rows)} строк")
            
            tables.append(table_rows)
        
        new_content[heading] = {
            'paragraphs': paragraphs,
            'tables': tables,
            'original_heading': original_heading  # СОХРАНЯЕМ оригинальный заголовок
        }
        
        print(f"✓ Сгенерировано {len(paragraphs)} параграфов, {len(tables)} таблиц")
    
    return new_content


def create_document_from_structure(structure, new_content, output_path, doc_title="", doc_description=""):
    """
    Создать новый документ С НУЛЯ на основе структуры шаблона
    (БЕЗ исходного файла)
    """
    print("\n=== СОЗДАНИЕ ДОКУМЕНТА С НУЛЯ ===")
    
    # Создать новый пустой документ
    doc = Document()
    
    # Добавить заголовок документа
    title = doc.add_heading(doc_title, level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Пройтись по структуре и добавить контент
    for section in structure:
        if section['type'] != 'section':
            continue
        
        heading = section['heading']
        level = section['level']
        
        # Найти переведённый заголовок в new_content
        translated_heading = heading
        for sect_name in new_content.keys():
            original = new_content[sect_name].get('original_heading', sect_name)
            if original == heading or sect_name == heading:
                translated_heading = sect_name
                break
        
        print(f"Добавление секции: {translated_heading}")
        
        # Добавить заголовок
        doc.add_heading(translated_heading, level=level)
        
        # Добавить параграфы
        if translated_heading in new_content:
            paragraphs = new_content[translated_heading].get('paragraphs', [])
            
            for para_text in paragraphs:
                if para_text:
                    p = doc.add_paragraph(para_text)
                    print(f"  + Параграф: {para_text[:60]}...")
            
            # Добавить таблицы
            tables_data = new_content[translated_heading].get('tables', [])
            
            for table_data in tables_data:
                if not table_data:
                    continue
                
                # Создать таблицу
                rows_count = len(table_data)
                cols_count = len(table_data[0]) if table_data else 0
                
                if rows_count > 0 and cols_count > 0:
                    table = doc.add_table(rows=rows_count, cols=cols_count)
                    table.style = 'Light Grid Accent 1'
                    
                    # Заполнить таблицу
                    for row_idx, row_data in enumerate(table_data):
                        for col_idx, cell_value in enumerate(row_data):
                            if col_idx < len(table.rows[row_idx].cells):
                                table.rows[row_idx].cells[col_idx].text = str(cell_value)
                    
                    print(f"  + Таблица: {rows_count}x{cols_count}")
    
    # Сохранить документ
    doc.save(output_path)
    print(f"✅ Документ сохранён: {output_path}")


def create_new_document(template_path, template_doc, structure, new_content, output_path, doc_title="", doc_description="", translate_mode=False):
    """
    Создание нового документа
    ПРОСТОЙ ПОДХОД: копируем шаблон и заменяем текст
    """
    print("\n=== СОЗДАНИЕ НОВОГО ДОКУМЕНТА ===")
    
    # Создаём копию шаблона
    import shutil
    temp_output = output_path + '.tmp'
    shutil.copy(template_path, temp_output)
    
    # Открываем копию для редактирования
    doc = Document(temp_output)
    
    current_section = None
    section_para_counter = {}
    
    # ЗАЩИТА СЛУЖЕБНЫХ ЭЛЕМЕНТОВ
    protected_indices = set()
    
    print("\n🔒 Поиск служебных элементов для защиты...")
    
    for i, para in enumerate(doc.paragraphs[:30]):  # Проверяем первые 30 параграфов
        text = para.text.strip().lower()
        
        # Защищаем служебные элементы
        if any(word in text for word in [
            'согласован', 'утвержд', 'одобр', 'директор', 'министр',
            'республик', 'узбекистан', 'позиция', '___', 'компания',
            'tasdiqlangan', 'kelishilgan', 'ruxsat', 'lavozim'  # Узбекский
        ]):
            protected_indices.add(i)
            print(f"  Защищён №{i}: {text[:50]}...")
    
    print(f"Всего защищено: {len(protected_indices)} параграфов\n")
    
    for para_idx, para in enumerate(doc.paragraphs):
        # ПРОПУСКАЕМ защищённые параграфы
        if para_idx in protected_indices:
            continue
        
        text = para.text.strip()
        
        if not text:
            continue
        
        # Проверяем - это заголовок?
        if is_heading(para):
            # НОВОЕ: Перевод заголовков если они на другом языке
            # Проверяем есть ли кириллица (русский текст)
            has_cyrillic = any(c in 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ' for c in text)
            
            # ПЕРЕВОД ЗАГОЛОВКА если нужно
            if translate_mode and not has_cyrillic and len(text) > 3:
                # Найти переведённый заголовок в new_content
                translated_heading = None
                for sect_name in new_content.keys():
                    # Проверить оригинальный заголовок
                    original = new_content[sect_name].get('original_heading', sect_name)
                    if original in text or text in original:
                        translated_heading = sect_name
                        break
                
                if translated_heading:
                    # ЗАМЕНИТЬ заголовок в документе!
                    print(f"  🌐 Перевод заголовка: '{text[:50]}' → '{translated_heading[:50]}'")
                    
                    # Очистить и заменить текст параграфа
                    for run in para.runs:
                        run.text = ''
                    if para.runs:
                        para.runs[0].text = translated_heading
                    else:
                        para.add_run(translated_heading)
                    
                    text = translated_heading  # Обновить для поиска секции
            
            # Если заголовок НЕ на русском - оставляем как есть (не переводим заголовки)
            # Просто ищем эту секцию в new_content
            current_section = None
            for sect_name in new_content.keys():
                # Также проверяем по оригинальному заголовку
                original = new_content[sect_name].get('original_heading', sect_name)
                if sect_name in text or text in sect_name or original in text or text in original:
                    current_section = sect_name
                    section_para_counter[sect_name] = 0
                    print(f"Заголовок: {text[:50]}")
                    break
        
        # Если это параграф внутри секции - заменить текст
        elif current_section and current_section in new_content:
            content = new_content[current_section]
            paragraphs = content.get('paragraphs', [])
            
            idx = section_para_counter.get(current_section, 0)
            
            # ВАЖНО: Заменять только если есть сгенерированный текст
            if idx < len(paragraphs) and paragraphs[idx]:
                new_text = paragraphs[idx]
                # Заменить текст в параграфе
                for run in para.runs:
                    run.text = ''
                if para.runs:
                    para.runs[0].text = new_text
                else:
                    para.add_run(new_text)
                
                section_para_counter[current_section] = idx + 1
                print(f"  Параграф {idx+1}: {new_text[:60]}...")
            # Если нет сгенерированного текста - оставить оригинал
            else:
                print(f"  Параграф {idx+1}: оставлен оригинал (нет сгенерированного текста)")
    
    # Обработка таблиц
    table_section_counter = {}
    
    print("\n📊 Обработка таблиц...")
    
    for table_idx, table in enumerate(doc.tables):
        # ЗАЩИТА: Пропускаем первые 3 таблицы (обычно служебные)
        if table_idx < 3:
            first_cell = table.rows[0].cells[0].text.lower() if table.rows else ""
            
            # Проверяем - точно ли это служебная таблица
            is_service = any(word in first_cell for word in [
                'согласован', 'утвержд', 'директор', 'компания',
                'tasdiqlangan', 'kelishilgan'
            ])
            
            if is_service or table_idx < 2:  # Первые 2 всегда защищаем
                print(f"  🔒 Таблица №{table_idx+1}: ЗАЩИЩЕНА (служебная)")
                continue
        
        # Найти в какой секции эта таблица
        for sect_name, content in new_content.items():
            tables_data = content.get('tables', [])
            
            if tables_data:
                if sect_name not in table_section_counter:
                    table_section_counter[sect_name] = 0
                
                idx = table_section_counter[sect_name]
                
                if idx < len(tables_data):
                    new_table_data = tables_data[idx]
                    
                    # Заменить данные в таблице (КРОМЕ заголовков если они служебные)
                    for row_idx, row in enumerate(table.rows):
                        if row_idx >= len(new_table_data):
                            break
                        
                        # Пропускаем заголовок таблицы (первую строку)
                        if row_idx == 0:
                            continue
                        
                        for col_idx, cell in enumerate(row.cells):
                            if col_idx >= len(new_table_data[row_idx]):
                                break
                            
                            cell.text = new_table_data[row_idx][col_idx]
                    
                    table_section_counter[sect_name] = idx + 1
                    print(f"  ✓ Таблица №{table_idx+1}: обновлена {len(new_table_data)}x{len(new_table_data[0])}")
                    break
    
    # Сохранить
    doc.save(output_path)
    
    # НОВОЕ: Валидация качества итогового документа
    if QUALITY_CHECKER_AVAILABLE:
        print("\n=== ПРОВЕРКА КАЧЕСТВА ===")
        all_paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        
        quality_report = validate_document_quality(all_paragraphs, doc_title, doc_description)
        
        print(f"📊 Оценка качества: {quality_report['score']:.1f}/10")
        print(f"  Проблемных мест: {quality_report['problematic_paragraphs']}")
        print(f"  Повторов: {quality_report['duplicates']}")
        
        if quality_report['score'] < 7.0:
            print("⚠️  Внимание: Качество ниже ожидаемого, рекомендуется проверка")
        elif quality_report['score'] >= 8.5:
            print("✅ Отличное качество!")
    else:
        print("\n⚠️  Проверка качества пропущена (модуль не установлен)")
    
    # Удалить временный файл
    import os
    if os.path.exists(temp_output):
        os.remove(temp_output)
    
    print(f"\n✓ Документ сохранён: {output_path}")
    return output_path


def process_document(template_path, doc_title, doc_description, model_name="gpt-oss:latest"):
    """Главная функция обработки"""
    print("\n" + "="*60)
    print("НАЧАЛО ОБРАБОТКИ ДОКУМЕНТА")
    print("="*60)
    
    ollama = OllamaClient(model=model_name)
    
    if not ollama.is_available():
        return None, "Ollama не доступен. Запустите: ollama serve"
    
    try:
        # Шаг 1: Анализ с AI Модель 1
        structure, template_doc = analyze_document(template_path, ollama)
        
        # Шаг 2: Генерация с AI Модель 2
        new_content = generate_new_content(structure, doc_title, doc_description, ollama)
        
        # Определяем нужен ли режим перевода
        translate_mode = any(word in doc_description.lower() for word in [
            'перевести', 'translate', 'на русский', 'to russian', 'tarjima'
        ])
        
        # Шаг 3: Создание документа
        output_filename = f"{secure_filename(doc_title)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
        
        create_new_document(template_path, template_doc, structure, new_content, output_path, doc_title, doc_description, translate_mode)
        
        print("\n" + "="*60)
        print("ГОТОВО!")
        print("="*60)
        
        return output_filename, None
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return None, str(e)


# Flask Routes

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/check-ollama', methods=['GET'])
def check_ollama():
    ollama = OllamaClient()
    available = ollama.is_available()
    
    models = []
    if available:
        try:
            response = requests.get("http://localhost:11434/api/tags", timeout=2)
            if response.status_code == 200:
                data = response.json()
                models = [m['name'] for m in data.get('models', [])]
        except:
            pass
    
    return jsonify({'available': available, 'models': models})


@app.route('/api/upload', methods=['POST'])
def upload_template():
    if 'file' not in request.files:
        return jsonify({'error': 'Нет файла'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Файл не выбран'}), 400
    
    if not file.filename.endswith('.docx'):
        return jsonify({'error': 'Только .docx файлы'}), 400
    
    filename = secure_filename(file.filename)
    unique_filename = f"{uuid.uuid4().hex}_{filename}"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
    file.save(filepath)
    
    try:
        # Быстрый анализ
        doc = Document(filepath)
        
        preview = []
        for para in doc.paragraphs[:20]:
            if is_heading(para):
                preview.append({
                    'type': 'heading',
                    'text': para.text,
                    'level': get_heading_level(para)
                })
        
        return jsonify({
            'success': True,
            'filename': unique_filename,
            'original_name': filename,
            'structure': preview
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/generate', methods=['POST'])
def generate_document():
    data = request.json
    
    template_filename = data.get('template')
    doc_title = data.get('title', 'Документ')
    doc_description = data.get('description', '')
    model_name = data.get('model', 'gpt-oss:latest')
    
    if not template_filename:
        return jsonify({'error': 'Нет шаблона'}), 400
    
    template_path = os.path.join(app.config['UPLOAD_FOLDER'], template_filename)
    
    if not os.path.exists(template_path):
        return jsonify({'error': 'Файл не найден'}), 404
    
    output_filename, error = process_document(
        template_path, doc_title, doc_description, model_name
    )
    
    if error:
        return jsonify({'error': error}), 500
    
    return jsonify({'success': True, 'filename': output_filename})


# ============================================================
# API ДЛЯ УПРАВЛЕНИЯ ШАБЛОНАМИ
# ============================================================

@app.route('/api/templates', methods=['GET'])
def get_templates():
    """Получить список всех шаблонов"""
    if not template_manager:
        return jsonify({'error': 'Template manager not available'}), 500
    
    try:
        templates = template_manager.list_templates()
        return jsonify({
            'success': True,
            'templates': templates
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/templates/<template_id>', methods=['GET'])
def get_template(template_id):
    """Получить информацию о конкретном шаблоне"""
    if not template_manager:
        return jsonify({'error': 'Template manager not available'}), 500
    
    try:
        template_data = template_manager.load_template(template_id)
        return jsonify({
            'success': True,
            'template': template_data
        })
    except FileNotFoundError:
        return jsonify({'error': 'Template not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/templates', methods=['POST'])
def save_template():
    """Сохранить новый шаблон"""
    if not template_manager:
        return jsonify({'error': 'Template manager not available'}), 500
    
    try:
        data = request.json
        
        # Получить параметры
        template_name = data.get('name')
        template_file = data.get('file')  # Путь к загруженному файлу
        description = data.get('description', '')
        language = data.get('language', 'russian')
        
        if not template_name or not template_file:
            return jsonify({'error': 'Name and file required'}), 400
        
        # Проверить что файл существует
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], template_file)
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Проанализировать структуру документа
        ollama = OllamaClient()
        structure, _ = analyze_document(file_path, ollama)
        
        # Сохранить как шаблон
        template_id = template_manager.save_template(
            name=template_name,
            structure=structure,
            description=description,
            language=language
        )
        
        return jsonify({
            'success': True,
            'template_id': template_id,
            'message': f'Шаблон "{template_name}" сохранён'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/templates/<template_id>', methods=['DELETE'])
def delete_template(template_id):
    """Удалить шаблон"""
    if not template_manager:
        return jsonify({'error': 'Template manager not available'}), 500
    
    try:
        success = template_manager.delete_template(template_id)
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Шаблон удалён'
            })
        else:
            return jsonify({'error': 'Template not found'}), 404
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/generate-from-template', methods=['POST'])
def generate_from_template():
    """
    Генерировать документ из сохранённого шаблона
    БЕЗ ЗАГРУЗКИ исходного документа!
    """
    if not template_manager:
        return jsonify({'error': 'Template manager not available'}), 500
    
    try:
        data = request.json
        
        # Получить параметры
        template_id = data.get('template_id')
        doc_title = data.get('title')
        doc_description = data.get('description')
        
        if not template_id or not doc_title or not doc_description:
            return jsonify({'error': 'Template ID, title and description required'}), 400
        
        print(f"\n{'='*60}")
        print(f"ГЕНЕРАЦИЯ ИЗ ШАБЛОНА: {template_id}")
        print(f"{'='*60}")
        
        # Загрузить шаблон
        template_data = template_manager.load_template(template_id)
        structure = template_data['structure']
        
        print(f"✅ Шаблон загружен: {template_data['metadata']['name']}")
        print(f"   Секций: {template_data['metadata']['sections_count']}")
        print(f"   Таблиц: {template_data['metadata']['tables_count']}")
        
        # Инициализировать Ollama
        ollama = OllamaClient()
        
        # Генерация контента (AI Модель 2)
        new_content = generate_new_content(structure, doc_title, doc_description, ollama)
        
        # Создать новый документ
        # ВАЖНО: Используем пустой шаблон или создаём с нуля
        output_filename = f"{secure_filename(doc_title)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
        
        # Создать документ с нуля на основе структуры
        create_document_from_structure(structure, new_content, output_path, doc_title, doc_description)
        
        print(f"\n{'='*60}")
        print("ГОТОВО!")
        print(f"{'='*60}\n")
        
        return jsonify({
            'success': True,
            'filename': output_filename,
            'message': f'Документ "{doc_title}" создан из шаблона'
        })
        
    except FileNotFoundError:
        return jsonify({'error': 'Template not found'}), 404
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/download/<filename>')
def download_file(filename):
    filepath = os.path.join(app.config['OUTPUT_FOLDER'], filename)
    
    if not os.path.exists(filepath):
        return jsonify({'error': 'Файл не найден'}), 404
    
    return send_file(
        filepath,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )


if __name__ == '__main__':
    print("""
╔══════════════════════════════════════════════════════════╗
║       AI Document Generator - GPT-OSS Edition            ║
║                                                          ║
║  Убедитесь что Ollama запущен: ollama serve              ║
║  Откройте: http://localhost:5000                         ║
╚══════════════════════════════════════════════════════════╝
    """)
    app.run(debug=True, host='0.0.0.0', port=5000)
