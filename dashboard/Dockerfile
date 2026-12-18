# Dashboard image (Manishka's app). Build from the REPO ROOT.
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY .streamlit/ /app/.streamlit/
COPY dashboard/ /app/dashboard/
COPY docs/compliance_mapping.md /app/docs/compliance_mapping.md
COPY results/screenshot_eval.json results/cloud_eval.json /app/results/
RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8501
CMD ["streamlit", "run", "dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]