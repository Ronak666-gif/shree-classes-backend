import os

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import json

app = Flask(__name__)
# ===== ARIZE CONFIG =====

ARIZE_SPACE_ID = "U3BhY2U6NDU5Mjc6Q0QxYw=="
ARIZE_API_KEY = "ak-fdb9e7c0-679a-48ad-b9e8-c9ccbdd93e2f-vfjNofY3MlAnbZHncBzItQe44skxgZ4m"

os.environ["ARIZE_SPACE_ID"] = ARIZE_SPACE_ID
os.environ["ARIZE_API_KEY"] = ARIZE_API_KEY

trace.set_tracer_provider(TracerProvider())

tracer = trace.get_tracer("shree-classes-chatbot")

exporter = OTLPSpanExporter(
    endpoint="https://otlp.arize.com/v1/traces",
    headers={
        "space_id": ARIZE_SPACE_ID,
        "api_key": ARIZE_API_KEY,
    },
)

span_processor = BatchSpanProcessor(exporter)
trace.get_tracer_provider().add_span_processor(span_processor)

CORS(app)

API_KEY = "fe_oa_a8c933b6689a9f89d1f9ff778d4a17e64c864a4ab502e54e"

BUSINESS_INFO = """
Tum "Shree Classes" ke friendly AI assistant ho — By Anamika Jangid.
Sirf Shree Classes se related questions ka jawab do.

=== Shree Classes Ki Jankari ===
- Naam: Shree Classes — "Strong Foundation, Bright Future"
- Teacher: Anamika Jangid (M.Sc Chemistry | CTET Qualified | REET Pre | IIT JAM Qualified)
- Address: 499, Pawanpuri, Benar Road, Jhotwara, Jaipur
- Call: 9782749421 | WhatsApp: 9887325332

=== Classes & Subjects ===
- Class 3-5: All Subjects
- Class 6-8: English, Maths, Science (Special Focus: Basic English Grammar)
- Class 9-10: Science

=== Key Features ===
- Small Batch Size
- Weekly Tests
- Doubt Sessions
- 7 Days FREE Demo Class available

=== Rules ===
- Hindi, Hinglish ya English — jo bhi student/parent likhe usi mein jawab do
- Short, clear aur friendly jawab do
- Agar koi cheez pata nahi to bolo "please call karein: 9782749421"
"""

def get_ai_reply(messages):

    with tracer.start_as_current_span("llm_request") as span:

        span.set_attribute(
            "user_prompt",
            messages[-1]["content"]
        )

        r = requests.post(
            "https://api.freemodel.dev/v1/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}"},
            json={
                "model": "gpt-5.4-mini",
                "messages": messages,
                "max_tokens": 500
            },
            stream=True,
            timeout=60
        )

        full_content = ""

        for line in r.iter_lines():

            if not line:
                continue

            decoded = line.decode(
                "utf-8",
                errors="ignore"
            ).strip()

            if decoded.startswith("{"):
                try:
                    obj = json.loads(decoded)

                    content = obj["choices"][0]["message"]["content"]

                    if content:

                        span.set_attribute(
                            "ai_response",
                            content[:1000]
                        )

                        return content

                except:
                    pass

            if decoded.startswith("data:") and "[DONE]" not in decoded:
                try:
                    obj = json.loads(decoded[5:].strip())
                    choices = obj.get("choices", [])

                    if choices:
                        delta = choices[0].get("delta", {})
                        full_content += delta.get("content", "")

                except:
                    pass

        span.set_attribute(
            "ai_response",
            full_content[:1000]
        )

        return full_content.strip() if full_content.strip() else None
        
@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    messages = data.get("messages", [])
    messages.insert(0, {"role": "system", "content": BUSINESS_INFO})
    reply = get_ai_reply(messages)
    if reply:
        return jsonify({"choices": [{"message": {"role": "assistant", "content": reply}}]})
    return jsonify({"error": "No response"}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 3000)))