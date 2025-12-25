"""
Модуль постобработки для улучшения качества сгенерированного текста
Убирает машинный язык, повторы, нереалистичные метрики
"""

import re

class TextQualityChecker:
    """Проверка и улучшение качества текста"""
    
    def __init__(self, project_title, project_description):
        self.project_title = project_title
        self.project_description = project_description
        
        # Извлечь ключевые термины из описания
        self.extract_key_terms()
    
    def extract_key_terms(self):
        """Извлечь ключевые термины из описания проекта"""
        # Термины которые ДОЛЖНЫ быть в документе
        self.required_terms = []
        
        # Термины которых НЕ ДОЛЖНО быть
        self.forbidden_terms = []
        
        # Анализ описания
        desc_lower = self.project_description.lower()
        
        # Если про видеоаналитику
        if 'видео' in desc_lower or 'камер' in desc_lower or 'безопасность' in desc_lower:
            self.required_terms = ['видеоаналитика', 'камера', 'безопасность', 'детекция']
            self.forbidden_terms = ['электросет', 'аэрокосм', 'энергосист']
        
        # Если про электросети
        elif 'электро' in desc_lower or 'энерг' in desc_lower or 'сет' in desc_lower:
            self.required_terms = ['электросеть', 'энергосистема', 'мониторинг']
            self.forbidden_terms = ['видеоаналитика', 'камера', 'аэрокосм']
    
    def check_paragraph(self, text):
        """Проверить параграф на качество"""
        if not text or len(text.strip()) < 10:
            return True, []
        
        issues = []
        
        # Проверка 1: Машинный язык
        machine_patterns = [
            r'промышленность в мониторинге',
            r'приложение через',
            r'будет годом',
            r'узбекистан национальный',
            r'респу\b',
            r'будет года',
            r'система интерфейс к их',
            r'годен к использованию',
            r'данные управление к языку',
        ]
        
        for pattern in machine_patterns:
            if re.search(pattern, text.lower()):
                issues.append(f"Машинный язык: '{pattern}'")
        
        # Проверка 2: Смешение тем (запрещённые термины)
        for term in self.forbidden_terms:
            if term in text.lower():
                issues.append(f"Неподходящая тема: '{term}'")
        
        # Проверка 3: Нереалистичные метрики
        unrealistic_patterns = [
            (r'98%', 'слишком высокая точность без оговорок'),
            (r'99\.9%', 'нереалистичный uptime без резервирования'),
            (r'100%', 'абсолютные значения недостижимы'),
        ]
        
        for pattern, reason in unrealistic_patterns:
            if re.search(pattern, text):
                issues.append(f"Нереалистичная метрика: {reason}")
        
        # Проверка 4: Странные конструкции
        strange_patterns = [
            r'\d+\s+года\s+«',  # "2025 года «"
            r'«___»',  # Незаполненные поля
            r'Респу\s',  # Обрезанные слова
        ]
        
        for pattern in strange_patterns:
            if re.search(pattern, text):
                issues.append(f"Странная конструкция: '{pattern}'")
        
        is_ok = len(issues) == 0
        return is_ok, issues
    
    def fix_paragraph(self, text):
        """Исправить параграф"""
        if not text:
            return text
        
        original = text
        
        # Исправление 1: Удалить машинные фразы
        replacements = [
            (r'промышленность в мониторинге искусственный интеллект приложение через электричество',
             'система мониторинга'),
            (r'аэрокосмическая промышленность в мониторинге',
             'система мониторинга'),
            (r'узбекистан национальный',
             'национальный'),
            (r'респу\w*\s',
             'Республики '),
            (r'\d+ год «___»____________ будет годом',
             'В рамках проекта'),
            (r'будет годом, когда',
             'предусматривает'),
            (r'система интерфейс к их языкам',
             'интерфейс системы'),
            (r'годен к использованию программирование к языку',
             'язык программирования'),
            (r'данные управление к языку',
             'язык управления данными'),
        ]
        
        for pattern, replacement in replacements:
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        # Исправление 2: Метрики более реалистичные
        # 98% -> 95%
        text = re.sub(r'\b98%', '95%', text)
        # 99.9% -> 99%
        text = re.sub(r'\b99\.9%', '99%', text)
        # 100% -> не менее 98%
        text = re.sub(r'\b100%', 'не менее 98%', text)
        
        # Исправление 3: Убрать незаполненные поля
        text = re.sub(r'«___»\s*_+', '', text)
        
        # Исправление 4: Убрать двойные пробелы
        text = re.sub(r'\s+', ' ', text)
        
        # Если текст сильно изменился - вернуть оригинал
        if len(text) < len(original) * 0.5:
            return original
        
        return text.strip()
    
    def check_for_repetitions(self, paragraphs):
        """Найти повторяющиеся параграфы"""
        seen = {}
        duplicates = []
        
        for i, para in enumerate(paragraphs):
            # Нормализовать текст
            normalized = re.sub(r'\s+', ' ', para.lower().strip())
            
            if len(normalized) < 20:
                continue
            
            # Проверить точное совпадение
            if normalized in seen:
                duplicates.append((i, seen[normalized], para))
            else:
                seen[normalized] = i
            
            # Проверить похожесть (>80% совпадение)
            for other_norm, other_idx in seen.items():
                if other_norm == normalized:
                    continue
                
                # Простая проверка похожести по словам
                words1 = set(normalized.split())
                words2 = set(other_norm.split())
                
                if len(words1) > 5 and len(words2) > 5:
                    similarity = len(words1 & words2) / len(words1 | words2)
                    
                    if similarity > 0.8:
                        duplicates.append((i, other_idx, para))
                        break
        
        return duplicates


def improve_text_quality(text, project_title, project_description):
    """Улучшить качество одного параграфа"""
    checker = TextQualityChecker(project_title, project_description)
    
    # Проверить
    is_ok, issues = checker.check_paragraph(text)
    
    # Если есть проблемы - исправить
    if not is_ok:
        text = checker.fix_paragraph(text)
    
    return text


def validate_document_quality(paragraphs, project_title, project_description):
    """Проверить качество всего документа"""
    checker = TextQualityChecker(project_title, project_description)
    
    total_issues = 0
    problematic_paragraphs = []
    
    for i, para in enumerate(paragraphs):
        is_ok, issues = checker.check_paragraph(para)
        
        if not is_ok:
            total_issues += len(issues)
            problematic_paragraphs.append((i, para, issues))
    
    # Проверить повторы
    duplicates = checker.check_for_repetitions(paragraphs)
    
    quality_score = 10.0
    
    # Штрафы
    if total_issues > 0:
        quality_score -= min(3.0, total_issues * 0.3)
    
    if len(duplicates) > 0:
        quality_score -= min(2.0, len(duplicates) * 0.5)
    
    report = {
        'score': max(0, quality_score),
        'total_issues': total_issues,
        'problematic_paragraphs': len(problematic_paragraphs),
        'duplicates': len(duplicates),
        'details': problematic_paragraphs[:5],  # Первые 5 проблем
    }
    
    return report
