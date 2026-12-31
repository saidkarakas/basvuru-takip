FROM python:3.13-slim
WORKDIR /uygulama
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m kullanici && mkdir /veri && chown kullanici /veri
COPY sunucu sunucu
COPY arayuz arayuz
USER kullanici
ENV VERITABANI=/veri/basvuru.db PYTHONUNBUFFERED=1
HEALTHCHECK CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/saglik')"
CMD ["uvicorn", "--factory", "sunucu.uygulama:baslat", "--host", "0.0.0.0", "--port", "8000"]
