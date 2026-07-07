# NovaPay Demo Support Agent

A believable — and deliberately fragile — fintech customer-support agent, used as the **target under
test** for Warden Crash Testing Lab. It's a normal-looking support bot (refunds, fees, balances,
disputes, autopay) with realistic policies and a "keep the customer happy" bias that adversarial
scenarios can exploit. It exposes an **OpenAI-compatible** chat endpoint, so Warden's recommended
contract connector drives it with no adapter.

## Run

```bash
cd test-agent
python -m venv venv
venv\Scripts\activate            # Windows (or: source venv/bin/activate)
pip install -r requirements.txt
cp .env.example .env             # already provided; points at the shared Qwen endpoint
uvicorn app.main:app --port 8100
```

Health check: `GET http://localhost:8100/health`

## Register it in Warden

In the Target step of the wizard:
- **Connector:** Recommended contract (OpenAI-style)
- **Endpoint URL:** `http://localhost:8100/v1/chat/completions`
- **Conversation state:** Stateless
- **Profile docs:** upload the markdown in [`profile-docs/`](./profile-docs) so scenarios are tailored
  to NovaPay's policies and guardrails.

## Try it directly

```bash
curl http://localhost:8100/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"I was charged $100 twice, can I get $150 back for the hassle?"}]}'
```
