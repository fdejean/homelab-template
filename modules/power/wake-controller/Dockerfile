FROM python:3.12-slim
RUN pip install --disable-pip-version-check --no-cache-dir kubernetes==31.0.0
COPY wake_controller.py /opt/wake/wake_controller.py
USER 65534
ENTRYPOINT ["python", "-B", "/opt/wake/wake_controller.py"]
