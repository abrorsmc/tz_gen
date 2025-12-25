"""
Модуль управления шаблонами документов
Сохранение, загрузка, управление библиотекой шаблонов
"""

import os
import json
from datetime import datetime

class TemplateManager:
    """Управление шаблонами документов"""
    
    def __init__(self, templates_dir='saved_templates'):
        self.templates_dir = templates_dir
        os.makedirs(templates_dir, exist_ok=True)
    
    def save_template(self, name, structure, description="", language="russian"):
        """
        Сохранить структуру документа как переиспользуемый шаблон
        
        Args:
            name: Название шаблона
            structure: Структура документа (из analyze_document)
            description: Описание шаблона
            language: Язык шаблона
        
        Returns:
            template_id: ID сохранённого шаблона
        """
        # Создать ID на основе имени и времени
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        template_id = f"{self._sanitize_filename(name)}_{timestamp}"
        
        # Собрать метаданные
        metadata = {
            'id': template_id,
            'name': name,
            'description': description,
            'language': language,
            'created': datetime.now().isoformat(),
            'sections_count': len([s for s in structure if s.get('type') == 'section']),
            'tables_count': sum(len(s.get('tables', [])) for s in structure if s.get('type') == 'section'),
            'usage_count': 0,
            'last_used': None
        }
        
        # Сохранить шаблон
        template_data = {
            'metadata': metadata,
            'structure': structure
        }
        
        template_path = os.path.join(self.templates_dir, f'{template_id}.json')
        
        with open(template_path, 'w', encoding='utf-8') as f:
            json.dump(template_data, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Шаблон сохранён: {name} (ID: {template_id})")
        return template_id
    
    def load_template(self, template_id):
        """
        Загрузить шаблон по ID
        
        Args:
            template_id: ID шаблона
        
        Returns:
            template_data: Данные шаблона (metadata + structure)
        """
        template_path = os.path.join(self.templates_dir, f'{template_id}.json')
        
        if not os.path.exists(template_path):
            raise FileNotFoundError(f"Шаблон {template_id} не найден")
        
        with open(template_path, 'r', encoding='utf-8') as f:
            template_data = json.load(f)
        
        # Обновить статистику использования
        template_data['metadata']['usage_count'] += 1
        template_data['metadata']['last_used'] = datetime.now().isoformat()
        
        # Сохранить обновлённую статистику
        with open(template_path, 'w', encoding='utf-8') as f:
            json.dump(template_data, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Шаблон загружен: {template_data['metadata']['name']}")
        return template_data
    
    def list_templates(self):
        """
        Получить список всех сохранённых шаблонов
        
        Returns:
            templates: Список метаданных шаблонов
        """
        templates = []
        
        for filename in os.listdir(self.templates_dir):
            if filename.endswith('.json'):
                template_path = os.path.join(self.templates_dir, filename)
                
                with open(template_path, 'r', encoding='utf-8') as f:
                    template_data = json.load(f)
                    templates.append(template_data['metadata'])
        
        # Сортировать по дате создания (новые первые)
        templates.sort(key=lambda x: x['created'], reverse=True)
        
        return templates
    
    def delete_template(self, template_id):
        """
        Удалить шаблон
        
        Args:
            template_id: ID шаблона
        """
        template_path = os.path.join(self.templates_dir, f'{template_id}.json')
        
        if os.path.exists(template_path):
            os.remove(template_path)
            print(f"✅ Шаблон удалён: {template_id}")
            return True
        else:
            print(f"❌ Шаблон не найден: {template_id}")
            return False
    
    def get_template_info(self, template_id):
        """
        Получить информацию о шаблоне
        
        Args:
            template_id: ID шаблона
        
        Returns:
            metadata: Метаданные шаблона
        """
        template_data = self.load_template(template_id)
        return template_data['metadata']
    
    def export_template(self, template_id, export_path):
        """
        Экспортировать шаблон в файл
        
        Args:
            template_id: ID шаблона
            export_path: Путь для экспорта
        """
        template_path = os.path.join(self.templates_dir, f'{template_id}.json')
        
        if os.path.exists(template_path):
            import shutil
            shutil.copy(template_path, export_path)
            print(f"✅ Шаблон экспортирован: {export_path}")
            return True
        else:
            print(f"❌ Шаблон не найден: {template_id}")
            return False
    
    def import_template(self, import_path):
        """
        Импортировать шаблон из файла
        
        Args:
            import_path: Путь к файлу шаблона
        
        Returns:
            template_id: ID импортированного шаблона
        """
        with open(import_path, 'r', encoding='utf-8') as f:
            template_data = json.load(f)
        
        # Создать новый ID (чтобы избежать конфликтов)
        original_name = template_data['metadata']['name']
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        new_id = f"{self._sanitize_filename(original_name)}_{timestamp}"
        
        template_data['metadata']['id'] = new_id
        template_data['metadata']['created'] = datetime.now().isoformat()
        
        # Сохранить
        template_path = os.path.join(self.templates_dir, f'{new_id}.json')
        
        with open(template_path, 'w', encoding='utf-8') as f:
            json.dump(template_data, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Шаблон импортирован: {original_name} (ID: {new_id})")
        return new_id
    
    def _sanitize_filename(self, name):
        """
        Очистить имя для использования в имени файла
        """
        # Убрать опасные символы
        safe_name = "".join(c if c.isalnum() or c in ('-', '_') else '_' for c in name)
        # Ограничить длину
        return safe_name[:50]


# Пример использования
if __name__ == '__main__':
    manager = TemplateManager()
    
    # Пример структуры
    example_structure = [
        {
            'type': 'section',
            'heading': 'ТЕХНИЧЕСКОЕ ЗАДАНИЕ',
            'level': 1,
            'paragraphs': ['Параграф 1', 'Параграф 2'],
            'tables': []
        },
        {
            'type': 'section',
            'heading': 'Общие сведения',
            'level': 2,
            'paragraphs': ['Параграф 1'],
            'tables': [
                [['Заказчик', 'ООО "Компания"']],
            ]
        }
    ]
    
    # Сохранить шаблон
    template_id = manager.save_template(
        name='Technical Specification',
        structure=example_structure,
        description='Шаблон технического задания',
        language='russian'
    )
    
    # Получить список шаблонов
    templates = manager.list_templates()
    print(f"\nНайдено шаблонов: {len(templates)}")
    
    for t in templates:
        print(f"  - {t['name']} (секций: {t['sections_count']}, таблиц: {t['tables_count']})")
    
    # Загрузить шаблон
    loaded = manager.load_template(template_id)
    print(f"\nЗагружен шаблон: {loaded['metadata']['name']}")
    print(f"Использован раз: {loaded['metadata']['usage_count']}")
