"""
Модуль определения языка текста и адаптации генерации
"""

def detect_language(text):
    """
    Автоматически определить язык текста
    
    Возвращает: 'russian', 'uzbek', 'english', 'mixed'
    """
    if not text or len(text) < 10:
        return 'russian'  # По умолчанию
    
    text_lower = text.lower()
    
    # Подсчёт символов разных алфавитов
    cyrillic_count = sum(1 for c in text if c in 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ')
    latin_count = sum(1 for c in text if c in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ')
    
    # Ключевые слова для определения языка
    uzbek_keywords = ['tizim', "ma'lumot", "qo'yila", 'talablar', 'axborot', 'dastur', 
                     'ishlab', 'chiqish', 'talab', 'natija', 'vazifa']
    russian_keywords = ['система', 'данные', 'требования', 'информация', 'программа',
                       'разработка', 'задача', 'результат', 'функция']
    english_keywords = ['system', 'data', 'requirements', 'information', 'software',
                       'development', 'task', 'result', 'function']
    
    uzbek_score = sum(1 for word in uzbek_keywords if word in text_lower)
    russian_score = sum(1 for word in russian_keywords if word in text_lower)
    english_score = sum(1 for word in english_keywords if word in text_lower)
    
    # Определение языка по разным критериям
    if cyrillic_count > len(text) * 0.3:
        return 'russian'
    
    if uzbek_score >= 2 or (uzbek_score > 0 and latin_count > cyrillic_count):
        return 'uzbek'
    
    if english_score >= 2 or (english_score > russian_score and latin_count > cyrillic_count * 2):
        return 'english'
    
    if russian_score > 0 or cyrillic_count > 0:
        return 'russian'
    
    if latin_count > 0:
        return 'english'
    
    return 'russian'  # По умолчанию


def get_language_name(lang_code):
    """
    Получить название языка
    """
    names = {
        'russian': 'Русский',
        'uzbek': 'Узбекский',
        'english': 'Английский',
        'mixed': 'Смешанный'
    }
    return names.get(lang_code, 'Русский')


def get_language_instructions(lang_code):
    """
    Получить инструкции для AI на определённом языке
    """
    instructions = {
        'russian': {
            'system': 'Ты - профессиональный технический писатель. Пиши ТОЛЬКО на русском языке.',
            'language_note': 'КРИТИЧЕСКИ ВАЖНО: Пиши ТОЛЬКО на РУССКОМ языке!',
            'example_words': 'система, данные, требования, функция'
        },
        'uzbek': {
            'system': "Siz professional texnik yozuvchi. FAQAT o'zbek tilida yozing.",
            'language_note': "JUDA MUHIM: FAQAT O'ZBEK tilida yozing!",
            'example_words': 'tizim, ma\'lumot, talab, funksiya'
        },
        'english': {
            'system': 'You are a professional technical writer. Write ONLY in English.',
            'language_note': 'CRITICALLY IMPORTANT: Write ONLY in ENGLISH!',
            'example_words': 'system, data, requirements, function'
        }
    }
    
    return instructions.get(lang_code, instructions['russian'])


def adapt_prompt_to_language(base_prompt, lang_code, doc_title, doc_description):
    """
    Адаптировать промпт под определённый язык
    """
    lang_instr = get_language_instructions(lang_code)
    
    # Перевод ключевых фраз промпта
    if lang_code == 'uzbek':
        adapted = base_prompt.replace('НОВЫЙ ДОКУМЕНТ:', "YANGI HUJJAT:")
        adapted = adapted.replace('Название:', 'Nomi:')
        adapted = adapted.replace('Описание:', "Ta'rif:")
        adapted = adapted.replace('Заголовок:', 'Sarlavha:')
        adapted = adapted.replace('ЗАДАЧА:', 'VAZIFA:')
        adapted = adapted.replace('параграф', 'paragraf')
        adapted = adapted.replace('Напиши', 'Yozing')
        adapted = adapted.replace('на русском языке', "o'zbek tilida")
        adapted = adapted.replace('ОБЯЗАТЕЛЬНО', 'ALBATTA')
        
        # Добавить инструкцию по языку
        adapted = f"{lang_instr['language_note']}\n\n{adapted}"
        
    elif lang_code == 'english':
        adapted = base_prompt.replace('НОВЫЙ ДОКУМЕНТ:', 'NEW DOCUMENT:')
        adapted = adapted.replace('Название:', 'Title:')
        adapted = adapted.replace('Описание:', 'Description:')
        adapted = adapted.replace('Заголовок:', 'Heading:')
        adapted = adapted.replace('ЗАДАЧА:', 'TASK:')
        adapted = adapted.replace('параграф', 'paragraph')
        adapted = adapted.replace('Напиши', 'Write')
        adapted = adapted.replace('на русском языке', 'in English')
        adapted = adapted.replace('ОБЯЗАТЕЛЬНО', 'REQUIRED')
        
        # Добавить инструкцию по языку
        adapted = f"{lang_instr['language_note']}\n\n{adapted}"
        
    else:  # russian
        adapted = base_prompt
        # Усилить инструкцию
        if 'на русском языке' not in adapted.lower():
            adapted = f"{lang_instr['language_note']}\n\n{adapted}"
    
    return adapted
