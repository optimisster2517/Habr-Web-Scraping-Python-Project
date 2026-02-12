import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime
import time
from urllib.parse import urljoin

# Определяем список ключевых слов
KEYWORDS = ['дизайн', 'фото', 'web', 'python']

# Настройки для предотвращения блокировки
DELAY_BETWEEN_REQUESTS = 1  # секунды между запросами
MAX_ARTICLES_TO_ANALYZE = 20  # максимальное количество статей для анализа


def get_page_content(url, headers=None):
    """Получает содержимое страницы"""
    if headers is None:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        print(f"Ошибка при получении страницы {url}: {e}")
        return None


def get_articles_list():
    """Получает список статей со страницы Хабра"""
    url = 'https://habr.com/ru/articles/'
    return get_page_content(url)


def parse_articles_preview(html):
    """Парсит HTML и извлекает preview-информацию о статьях"""
    soup = BeautifulSoup(html, 'html.parser')
    articles = []

    # Современные селекторы для Хабра
    possible_selectors = [
        'article.tm-article-snippet',
        '.tm-article-snippet',
        'article[class*="tm-"]',
        'div[class*="tm-article"]',
        'article'
    ]

    article_elements = []
    for selector in possible_selectors:
        elements = soup.select(selector)
        if elements:
            article_elements = elements[:MAX_ARTICLES_TO_ANALYZE]
            break

    # Если стандартные селекторы не сработали, ищем по ссылкам
    if not article_elements:
        links = soup.find_all('a', href=re.compile(r'/articles/\d+'))
        if links:
            return parse_from_links(links[:MAX_ARTICLES_TO_ANALYZE], soup)

    # Обрабатываем найденные элементы статей
    for article in article_elements:
        try:
            # Ищем заголовок и ссылку
            title = ""
            link = ""

            # Различные варианты поиска заголовка
            title_selectors = [
                'h1 a', 'h2 a', 'h3 a',
                'a.tm-title__link',
                'a[class*="title"]',
                '.tm-title__link',
                '.tm-title',
                'h1', 'h2', 'h3'
            ]

            for selector in title_selectors:
                title_elem = article.select_one(selector)
                if title_elem:
                    title = title_elem.get_text(strip=True)
                    if title_elem.name == 'a':
                        link = title_elem.get('href', '')
                    break

            # Если не нашли ссылку в заголовке, ищем отдельно
            if not link:
                link_elem = article.find('a', href=re.compile(r'/articles/\d+'))
                if link_elem:
                    link = link_elem.get('href', '')

            # Формируем полную ссылку
            if link and not link.startswith('http'):
                link = urljoin('https://habr.com', link)

            if not title or not link:
                continue

            # Ищем preview текст
            preview = ""
            preview_selectors = [
                '.tm-article-body',
                '.tm-article-snippet__lead-link',
                '.post__text',
                '[class*="preview"]',
                '[class*="lead"]',
                'div[class*="text"] p',
                'p'
            ]

            for selector in preview_selectors:
                preview_elem = article.select_one(selector)
                if preview_elem:
                    preview_text = preview_elem.get_text(strip=True)
                    if len(preview_text) > 50:
                        preview = preview_text
                        break

            # Ищем дату
            date = "Дата не найдена"
            time_element = article.find('time')
            if time_element:
                date_str = time_element.get('datetime', '')
                if date_str:
                    try:
                        clean_date = date_str.replace('Z', '+00:00')
                        date_obj = datetime.fromisoformat(clean_date)
                        date = date_obj.strftime('%Y-%m-%d %H:%M')
                    except:
                        date = time_element.get_text(strip=True)
                else:
                    date = time_element.get_text(strip=True)

            # Собираем preview текст для поиска
            preview_text = f"{title} {preview}".lower()

            articles.append({
                'title': title,
                'link': link,
                'date': date,
                'preview_text': preview_text,
                'full_text': None  # Будет заполнено позже
            })

        except Exception as e:
            print(f"Ошибка при обработке статьи: {e}")
            continue

    return articles


def parse_from_links(links, soup):
    """Альтернативный метод парсинга через ссылки на статьи"""
    articles = []

    for link in links:
        try:
            title = link.get_text(strip=True)
            if not title or len(title) < 10:
                continue

            href = link.get('href')
            full_link = f"https://habr.com{href}" if href.startswith('/') else href

            # Ищем preview и дату в родительских элементах
            preview_text = ""
            date = "Дата не найдена"

            # Поднимаемся по DOM дереву для поиска контейнера статьи
            parent = link
            for _ in range(5):
                parent = parent.find_parent()
                if not parent:
                    break

                # Ищем время
                time_elem = parent.find('time')
                if time_elem and date == "Дата не найдена":
                    date_str = time_elem.get('datetime', '')
                    if date_str:
                        try:
                            clean_date = date_str.replace('Z', '+00:00')
                            date_obj = datetime.fromisoformat(clean_date)
                            date = date_obj.strftime('%Y-%m-%d %H:%M')
                        except:
                            date = time_elem.get_text(strip=True)
                    else:
                        date = time_elem.get_text(strip=True)

                # Ищем preview
                if not preview_text:
                    text_elements = parent.find_all(['p', 'div'], string=True)
                    for elem in text_elements:
                        text = elem.get_text(strip=True)
                        if (len(text) > 50 and
                                not any(word in text.lower() for word in ['комментарий', 'читать', 'автор', 'тег'])):
                            preview_text = text[:300]
                            break

            search_text = f"{title} {preview_text}".lower()

            articles.append({
                'title': title,
                'link': full_link,
                'date': date,
                'preview_text': search_text,
                'full_text': None
            })

        except Exception as e:
            print(f"Ошибка при обработке ссылки: {e}")
            continue

    return articles


def get_full_article_text(article_url):
    """Получает полный текст статьи"""
    html = get_page_content(article_url)
    if not html:
        return ""

    soup = BeautifulSoup(html, 'html.parser')

    # Ищем основной контент статьи - современные селекторы для Хабра
    content_selectors = [
        '.tm-article-body',
        '.post__text',
        '.article-formatted-body',
        'div[class*="article-body"]',
        'div[class*="post-body"]',
        'article .tm-article-body',
        'main .tm-article-body'
    ]

    content = ""
    for selector in content_selectors:
        content_element = soup.select_one(selector)
        if content_element:
            content = content_element.get_text(strip=True)
            if len(content) > 100:  # Убеждаемся что получили содержательный текст
                break

    return content


def check_keywords_in_text(text, keywords):
    """Проверяет наличие ключевых слов в тексте"""
    text_lower = text.lower()
    found_keywords = []

    for keyword in keywords:
        if keyword.lower() in text_lower:
            found_keywords.append(keyword)

    return found_keywords


def analyze_articles(articles, keywords, analyze_full_text=False):
    """Анализирует статьи на наличие ключевых слов"""
    matched_articles = []

    for i, article in enumerate(articles):
        print(f"Анализ статьи {i + 1}/{len(articles)}: {article['title'][:50]}...")

        # Проверяем preview
        preview_keywords = check_keywords_in_text(article['preview_text'], keywords)

        full_text_keywords = []
        if analyze_full_text:
            # Добавляем задержку между запросами
            if i > 0:
                time.sleep(DELAY_BETWEEN_REQUESTS)

            # Получаем полный текст статьи
            full_text = get_full_article_text(article['link'])
            article['full_text'] = full_text.lower() if full_text else ""

            if article['full_text']:
                full_text_keywords = check_keywords_in_text(article['full_text'], keywords)

        # Объединяем найденные ключевые слова
        all_keywords = list(set(preview_keywords + full_text_keywords))

        if all_keywords:
            article['found_keywords'] = all_keywords
            article['found_in_preview'] = bool(preview_keywords)
            article['found_in_full_text'] = bool(full_text_keywords)
            matched_articles.append(article)

    return matched_articles


def print_results(matched_articles, analyze_full_text=False):
    """Выводит результаты поиска"""
    print(f"\nНайдено подходящих статей: {len(matched_articles)}")
    print(f"Ключевые слова: {', '.join(KEYWORDS)}")
    print("-" * 100)

    if not matched_articles:
        print("Статей, соответствующих критериям, не найдено.")
        return

    for article in matched_articles:
        print(f"{article['date']} – {article['title']} – {article['link']}")
        print(f"Найденные ключевые слова: {', '.join(article['found_keywords'])}")

        if analyze_full_text:
            preview_status = "✓" if article['found_in_preview'] else "✗"
            full_text_status = "✓" if article['found_in_full_text'] else "✗"
            print(f"Найдено в preview: {preview_status}, в полном тексте: {full_text_status}")

        print("-" * 100)


def main():
    """Основная функция"""
    print("=== Хабр парсер статей ===")
    print(f"Ключевые слова для поиска: {', '.join(KEYWORDS)}")

    # Выбор режима анализа
    mode = input(
        "\nВыберите режим:\n1 - Анализ только preview (быстро)\n2 - Анализ полного текста (медленно)\nВаш выбор (1 или 2): ").strip()
    analyze_full_text = mode == '2'

    if analyze_full_text:
        print(f"\nВНИМАНИЕ: Будет проанализировано максимум {MAX_ARTICLES_TO_ANALYZE} статей")
        print(f"Задержка между запросами: {DELAY_BETWEEN_REQUESTS} сек")

    print("\nПолучаем список статей с Хабра...")
    html = get_articles_list()

    if not html:
        print("Не удалось получить список статей")
        return

    print("Парсим preview статей...")
    articles = parse_articles_preview(html)
    print(f"Найдено статей для анализа: {len(articles)}")

    if not articles:
        print("Статьи не найдены. Возможно, изменилась структура сайта.")
        return

    print("Анализируем статьи на наличие ключевых слов...")
    matched_articles = analyze_articles(articles, KEYWORDS, analyze_full_text)

    print_results(matched_articles, analyze_full_text)

    # Показываем примеры найденных статей для отладки
    if not matched_articles and articles:
        print("\nПримеры найденных статей (первые 3):")
        for i, article in enumerate(articles[:3], 1):
            print(f"{i}. {article['title']}")


if __name__ == "__main__":
    main()