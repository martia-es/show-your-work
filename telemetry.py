"""OpenTelemetry: every step is a span, and every span is a line in data/spans.jsonl. Nothing leaves this computer.

It stores everything, prompts and bank data included. That is fine because all data here is invented;
with real customers personal data would have to be masked first.
"""
import json
from pathlib import Path

from opentelemetry import trace
from opentelemetry.instrumentation.langchain import LangchainInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

SPANS = Path(__file__).parent / "data" / "spans.jsonl"
tracer = trace.get_tracer("bank-assistant")


class FileExporter(SpanExporter):
    def export(self, spans) -> SpanExportResult:
        SPANS.parent.mkdir(exist_ok=True)
        with SPANS.open("a", encoding="utf-8") as out:
            for span in spans:
                if span.name == "anthropic.messages.create":
                    continue  # the SDK's copy of the LangChain span: keeping both would count tokens twice
                out.write(json.dumps(json.loads(span.to_json()), ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS


def start() -> None:
    provider = TracerProvider(resource=Resource.create({"service.name": "bank-assistant"}))
    provider.add_span_processor(SimpleSpanProcessor(FileExporter()))  # written as soon as each step ends
    trace.set_tracer_provider(provider)
    LangchainInstrumentor().instrument()  # records every model call: messages, answer, tokens, time


def step(name: str, **attributes):
    """A span for what is not a model call: the bank, the memory, the customer's yes or no."""
    return tracer.start_as_current_span(name, attributes={k: v for k, v in attributes.items() if v is not None})


def as_text(value) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
