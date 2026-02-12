import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime

# Определяем список ключевых слов
KEYWORDS = ['дизайн', 'фото', 'web', 'python']


def get_articles():
    """Получает список статей со страницы Хабра"""
    url = 'https://habr.com/ru/articles/'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        print(f"Ошибка при получении страницы: {e}")
        return None


def debug_html_structure(html):
    """Отладочная функция для изучения структуры HTML"""
    soup = BeautifulSoup(html, 'html.parser')

    print("=== ОТЛАДКА СТРУКТУРЫ HTML ===")
    print(f"Длина HTML: {len(html)} символов")

    # Ищем различные возможные селекторы для статей
    selectors_to_try = [
        ('article', 'article'),
        ('article с классом post', 'article[class*="post"]'),
        ('div с классом post', 'div[class*="post"]'),
        ('div с классом article', 'div[class*="article"]'),
        ('div с классом item', 'div[class*="item"]'),
        ('div с классом card', 'div[class*="card"]'),
        ('div с классом content', 'div[class*="content"]'),
        ('элементы с классом tm-article-snippet', '.tm-article-snippet'),
        ('элементы с tm- в классе', '[class*="tm-"]'),
        ('любые article', 'article'),
        ('h1 заголовки', 'h1'),
        ('h2 заголовки', 'h2'),
        ('h3 заголовки', 'h3'),
    ]

    for description, selector in selectors_to_try:
        elements = soup.select(selector)
        print(f"{description}: найдено {len(elements)} элементов")
        if elements:
            # Показываем первые несколько элементов
            for i, element in enumerate(elements[:3]):
                print(f"  Элемент {i + 1}:")
                print(f"    Тег: {element.name}")
                print(f"    Классы: {element.get('class', [])}")
                print(f"    Текст (первые 100 символов): {element.get_text(strip=True)[:100]}")
                print()

    # Попробуем найти ссылки на статьи
    print("\n=== ПОИСК ССЫЛОК НА СТАТЬИ ===")
    links = soup.find_all('a', href=re.compile(r'/articles/\d+'))
    print(f"Найдено ссылок на статьи (/articles/число): {len(links)}")

    for i, link in enumerate(links[:5]):
        print(f"Ссылка {i + 1}: {link.get('href')}")
        print(f"  Текст: {link.get_text(strip=True)[:100]}")
        print(f"  Классы: {link.get('class', [])}")
        print()

    # Ищем элементы времени
    print("=== ПОИСК ВРЕМЕНИ ===")
    time_elements = soup.find_all('time')
    print(f"Найдено элементов времени: {len(time_elements)}")
    for i, time_elem in enumerate(time_elements[:3]):
        print(f"Время {i + 1}: {time_elem.get('datetime', 'Нет datetime')} - {time_elem.get_text(strip=True)}")


def parse_articles_updated(html):
    """Обновленная функция парсинга с новыми селекторами"""
    soup = BeautifulSoup(html, 'html.parser')
    articles = []

    # Пробуем различные селекторы для поиска статей
    possible_selectors = [
        'article.tm-article-snippet',
        '.tm-article-snippet',
        'article[class*="post"]',
        'div[class*="post"]',
        'article',
        'div[class*="article"]',
        'div[class*="item"]'
    ]

    article_elements = []
    for selector in possible_selectors:
        elements = soup.select(selector)
        if elements:
            print(f"Используем селектор: {selector}, найдено: {len(elements)}")
            article_elements = elements
            break

    if not article_elements:
        print("Не найдены элементы статей со стандартными селекторами")
        # Пробуем найти ссылки на статьи и работать от них
        links = soup.find_all('a', href=re.compile(r'/articles/\d+'))
        if links:
            print(f"Найдено {len(links)} ссылок на статьи, пробуем извлечь информацию")
            for link in links[:10]:  # Ограничиваем количество
                try:
                    title = link.get_text(strip=True)
                    if not title:
                        continue

                    href = link.get('href')
                    full_link = f"https://habr.com{href}" if href.startswith('/') else href

                    # Ищем родительский контейнер для получения дополнительной информации
                    parent = link.find_parent()
                    preview_text = ""
                    date = "Дата не найдена"

                    # Ищем preview текст в родительских элементах
                    for _ in range(5):  # Проходим до 5 уровней вверх
                        if parent:
                            time_elem = parent.find('time')
                            if time_elem:
                                date_str = time_elem.get('datetime', '')
                                if date_str:
                                    try:
                                        date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                                        date = date_obj.strftime('%Y-%m-%d %H:%M')
                                    except:
                                        date = time_elem.get_text(strip=True)
                                else:
                                    date = time_elem.get_text(strip=True)

                            # Ищем текст превью
                            text_elements = parent.find_all(['p', 'div'], string=True)
                            for elem in text_elements:
                                text = elem.get_text(strip=True)
                                if len(text) > 50 and not any(
                                        word in text.lower() for word in ['комментарий', 'читать', 'автор']):
                                    preview_text = text[:300]
                                    break

                            if preview_text:
                                break
                            parent = parent.find_parent()
                        else:
                            break

                    search_text = f"{title} {preview_text}".lower()

                    articles.append({
                        'title': title,
                        'link': full_link,
                        'date': date,
                        'search_text': search_text,
                        'preview': preview_text[:200] if preview_text else "Превью не найдено"
                    })

                except Exception as e:
                    print(f"Ошибка при обработке ссылки: {e}")
                    continue
        return articles

    # Стандартная обработка найденных элементов
    for element in article_elements:
        try:
            # Ищем заголовок
            title = ""
            title_selectors = [
                'h1 a', 'h2 a', 'h3 a',
                'a.tm-title', 'a[class*="title"]',
                '.tm-title', '[class*="title"]',
                'h1', 'h2', 'h3'
            ]

            for selector in title_selectors:
                title_elem = element.select_one(selector)
                if title_elem:
                    title = title_elem.get_text(strip=True)
                    break

            if not title:
                continue

            # Ищем ссылку
            link = ""
            link_elem = element.find('a', href=re.compile(r'/articles/\d+'))
            if link_elem:
                link = link_elem.get('href')
                if link.startswith('/'):
                    link = f"https://habr.com{link}"

            # Ищем превью
            preview = ""
            preview_selectors = [
                '.tm-article-body', '.post__text', '[class*="preview"]',
                '[class*="snippet"]', 'p'
            ]

            for selector in preview_selectors:
                preview_elem = element.select_one(selector)
                if preview_elem:
                    preview = preview_elem.get_text(strip=True)
                    if len(preview) > 50:
                        break

            # Ищем дату
            date = "Дата не найдена"
            time_elem = element.find('time')
            if time_elem:
                date_str = time_elem.get('datetime', '')
                if date_str:
                    try:
                        date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                        date = date_obj.strftime('%Y-%m-%d %H:%M')
                    except:
                        date = time_elem.get_text(strip=True)
                else:
                    date = time_elem.get_text(strip=True)

            search_text = f"{title} {preview}".lower()

            articles.append({
                'title': title,
                'link': link,
                'date': date,
                'search_text': search_text,
                'preview': preview[:200] if preview else "Превью не найдено"
            })

        except Exception as e:
            print(f"Ошибка при обработке элемента: {e}")
            continue

    return articles


def filter_articles_by_keywords(articles, keywords):
    """Фильтрует статьи по ключевым словам"""
    filtered_articles = []

    for article in articles:
        for keyword in keywords:
            if keyword.lower() in article['search_text']:
                filtered_articles.append(article)
                break

    return filtered_articles


def main():
    """Основная функция"""
    print("=== ОТЛАДОЧНАЯ ВЕРСИЯ ПАРСЕРА ХАБРА ===")
    print("Получаем статьи с Хабра...")

    html = get_articles()
    if not html:
        print("Не удалось получить HTML")
        return

    # Отладка структуры HTML
    debug_html_structure(html)

    print("\n" + "=" * 60)
    print("ПАРСИНГ СТАТЕЙ")
    print("=" * 60)

    articles = parse_articles_updated(html)
    print(f"\nНайдено статей: {len(articles)}")

    if articles:
        print("\nПример найденных статей:")
        for i, article in enumerate(articles[:3]):
            print(f"\n{i + 1}. {article['title']}")
            print(f"   Ссылка: {article['link']}")
            print(f"   Дата: {article['date']}")
            print(f"   Превью: {article['preview']}")

    print(f"\nФильтруем по ключевым словам: {KEYWORDS}")
    filtered_articles = filter_articles_by_keywords(articles, KEYWORDS)

    print(f"\nНайдено подходящих статей: {len(filtered_articles)}")
    print("-" * 80)

    if filtered_articles:
        for article in filtered_articles:
            print(f"{article['date']} – {article['title']} – {article['link']}")
    else:
        print("Статей, соответствующих критериям, не найдено.")


if __name__ == "__main__":
    main()