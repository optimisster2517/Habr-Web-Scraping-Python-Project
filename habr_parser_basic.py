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


def parse_articles(html):
    """Парсит HTML и извлекает информацию о статьях"""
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
            article_elements = elements
            break

    # Если стандартные селекторы не сработали, ищем по ссылкам
    if not article_elements:
        links = soup.find_all('a', href=re.compile(r'/articles/\d+'))
        if links:
            return parse_from_links(links, soup)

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
                link = 'https://habr.com' + link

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
                        # Убираем timezone info для парсинга
                        clean_date = date_str.replace('Z', '+00:00')
                        date_obj = datetime.fromisoformat(clean_date)
                        date = date_obj.strftime('%Y-%m-%d %H:%M')
                    except:
                        date = time_element.get_text(strip=True)
                else:
                    date = time_element.get_text(strip=True)

            # Собираем все текстовые данные для поиска
            search_text = f"{title} {preview}".lower()

            articles.append({
                'title': title,
                'link': link,
                'date': date,
                'search_text': search_text
            })

        except Exception as e:
            print(f"Ошибка при обработке статьи: {e}")
            continue

    return articles


def parse_from_links(links, soup):
    """Альтернативный метод парсинга через ссылки на статьи"""
    articles = []

    for link in links[:20]:  # Ограничиваем количество для производительности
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
                'search_text': search_text
            })

        except Exception as e:
            print(f"Ошибка при обработке ссылки: {e}")
            continue

    return articles


def filter_articles_by_keywords(articles, keywords):
    """Фильтрует статьи по ключевым словам"""
    filtered_articles = []

    for article in articles:
        for keyword in keywords:
            if keyword.lower() in article['search_text']:
                filtered_articles.append(article)
                break  # Достаточно найти одно совпадение

    return filtered_articles


def main():
    """Основная функция"""
    print("Получаем статьи с Хабра...")
    html = get_articles()

    if not html:
        return

    print("Парсим статьи...")
    articles = parse_articles(html)
    print(f"Найдено статей: {len(articles)}")

    if len(articles) == 0:
        print("Возможно, изменилась структура сайта или проблемы с доступом")
        return

    print("Фильтруем по ключевым словам...")
    filtered_articles = filter_articles_by_keywords(articles, KEYWORDS)

    print(f"\nНайдено подходящих статей: {len(filtered_articles)}")
    print(f"Ключевые слова: {', '.join(KEYWORDS)}")
    print("-" * 80)

    if filtered_articles:
        for article in filtered_articles:
            print(f"{article['date']} – {article['title']} – {article['link']}")
    else:
        print("Статей, соответствующих критериям, не найдено.")

        # Показываем несколько примеров найденных статей для отладки
        if articles:
            print("\nПримеры найденных статей (первые 3):")
            for i, article in enumerate(articles[:3], 1):
                print(f"{i}. {article['title']}")


if __name__ == "__main__":
    main()