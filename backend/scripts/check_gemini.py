"""One small real call to verify configured model access; never prints the API key."""
import asyncio
import os
import httpx2


async def main():
    key = os.getenv('GEMINI_API_KEY')
    if not key:
        raise SystemExit('GEMINI_API_KEY is not configured')
    model = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    async with httpx2.AsyncClient(timeout=20) as http:
        response = await http.post(url, headers={'x-goog-api-key': key}, json={
            'contents': [{'role': 'user', 'parts': [{'text': 'Reply with OK.'}]}],
            'generationConfig': {'maxOutputTokens': 16}})
    if response.status_code != 200:
        raise SystemExit(f'Model {model} unavailable: HTTP {response.status_code}. Check project access and free quota.')
    print(f'Model {model} responded successfully; check your AI Studio project tier before sustained use.')


if __name__ == '__main__':
    asyncio.run(main())
