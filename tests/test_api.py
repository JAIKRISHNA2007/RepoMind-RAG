import io
import json
import asyncio
import unittest
import zipfile
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient
from repomind.app import app, generate, render_grounded_answer, citation_schema, GenerationError
from repomind.demo import FILES

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(app)
    def test_health(self):
        r=self.c.get("/api/health")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["status"],"ok")
    def test_demo(self):
        d=self.c.get("/api/demo").json()
        self.assertEqual(d["summary"]["files"],6)
        self.assertGreaterEqual(len(d["findings"]),4)
    def test_chat(self):
        r=self.c.post("/api/chat",json={"files":FILES,"question":"How does checkout work?"})
        self.assertEqual(r.status_code,200)
        data=r.json()
        self.assertEqual(data["generation"],"evidence-only")
        self.assertTrue(data["sources"])
        self.assertIn("[S1]",data["answer"])
    def test_followup(self):
        data=self.c.post("/api/chat",json={"files":FILES,"question":"Why does it crash?","history":[{"role":"user","text":"Explain average_price"}],"mode":"debug"}).json()
        self.assertIn("cartpilot/pricing.py",[s["path"] for s in data["sources"]])
    def test_unknown(self):
        d=self.c.post("/api/chat",json={"files":FILES,"question":"quantum entanglement astronomy"}).json()
        self.assertFalse(d["sources"])
        self.assertIn("No sufficiently relevant",d["answer"])
    def test_scan(self):
        d=self.c.post("/api/scan",json={"files":FILES}).json()
        self.assertTrue(d["findings"])
    def test_zip(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr("src/sample.py","def a():\n    return 1")
        d=self.c.post("/api/upload",content=buf.getvalue(),headers={"Content-Type":"application/zip"})
        self.assertEqual(d.status_code,200)
        self.assertEqual(d.json()["summary"]["files"],1)
    def test_bad_zip(self):
        self.assertEqual(self.c.post("/api/upload",content=b"bad").status_code,400)
    def test_bad_repo(self):
        self.assertEqual(self.c.post("/api/repository",json={"repository":"https://example.com/x"}).status_code,400)
    def test_missing_key(self):
        with patch.dict("os.environ",{"GROQ_API_KEY":""}):
            d=self.c.post("/api/chat",json={"files":FILES,"question":"checkout","use_ai":True}).json()
        self.assertEqual(d["generation"],"evidence-only")
        self.assertTrue(d["warnings"])
    def test_provider_success_and_failure(self):
        payload={"files":FILES,"question":"checkout","use_ai":True}
        with patch("repomind.app.generate",new_callable=AsyncMock,return_value="Checkout calls reserve [S1]."):
            data=self.c.post("/api/chat",json=payload,headers={"X-Groq-Key":"test-only"}).json()
            self.assertEqual(data["generation"],"groq")
        with patch("repomind.app.generate",new_callable=AsyncMock,side_effect=ValueError()):
            data=self.c.post("/api/chat",json=payload,headers={"X-Groq-Key":"test-only"}).json()
            self.assertEqual(data["generation"],"evidence-only")
            self.assertTrue(data["warnings"])
    def test_citation_validation(self):
        class MockClient:
            def __init__(self,*args,**kwargs):pass
            async def __aenter__(self):return self
            async def __aexit__(self,*args):pass
            async def post(self,*args,**kwargs):
                return httpx.Response(200,json={"choices":[{"message":{"content":"Invented citation [S99]"}}]},request=httpx.Request("POST","https://api.groq.com"))
        import asyncio
        with patch("repomind.app.httpx.AsyncClient",MockClient),self.assertRaises(ValueError):
            asyncio.run(generate("q","",[{"id":"S1","path":"a.py","start":1,"end":1,"content":"pass"}],[],"model","test","chat"))
    def test_structured_citations_render_and_validate(self):
        sources=[{"id":"S1"},{"id":"S2"}]
        def content(text,ids):
            return json.dumps({"sections":[{"text":text,"source_ids":ids}]})
        self.assertEqual(render_grounded_answer(content("Answer",["S1","S2"]),sources),"Answer [S1] [S2]")
        for invalid in (["S1","S99"],[],[1]):
            with self.assertRaises(GenerationError):
                render_grounded_answer(content("Answer",invalid),sources)
        self.assertEqual(render_grounded_answer(content("The code contains [S99]",["S1"]),sources),"The code contains S99 [S1]")
        self.assertEqual(citation_schema(sources)["properties"]["sections"]["items"]["properties"]["source_ids"]["items"]["enum"],["S1","S2"])
    def test_generation_retry_recovers_citation_failure(self):
        calls=[]
        def handler(req):
            calls.append(req)
            text=json.dumps({"sections":[{"text":"Checkout reserves stock.","source_ids":[] if len(calls)==1 else ["S1"]}]})
            return httpx.Response(200,json={"choices":[{"finish_reason":"stop","message":{"content":text}}]})
        original=httpx.AsyncClient
        with patch("repomind.app.httpx.AsyncClient",side_effect=lambda *a,**kw:original(transport=httpx.MockTransport(handler),trust_env=False)):
            result=self.c.post("/api/chat",json={"files":FILES,"question":"checkout","use_ai":True},headers={"X-Groq-Key":"mock"}).json()
        self.assertEqual(len(calls),2)
        self.assertEqual(json.loads(calls[0].content)["response_format"]["type"],"json_schema")
        self.assertEqual(result["generation"],"groq")
        self.assertIsNone(result["generation_issue"])
    def test_authentication_does_not_retry_or_leak_provider_response(self):
        calls=[]
        def handler(req):
            calls.append(req)
            return httpx.Response(401,json={"error":{"message":"DO_NOT_EXPOSE_THIS"}})
        original=httpx.AsyncClient
        with patch("repomind.app.httpx.AsyncClient",side_effect=lambda *a,**kw:original(transport=httpx.MockTransport(handler),trust_env=False)):
            result=self.c.post("/api/chat",json={"files":FILES,"question":"checkout","use_ai":True},headers={"X-Groq-Key":"mock"}).json()
        self.assertEqual(len(calls),1)
        self.assertEqual(result["generation_issue"],"authentication")
        self.assertEqual(result["generation"],"evidence-only")
        self.assertNotIn("DO_NOT_EXPOSE_THIS",str(result))
    def test_truncated_answer_retries_then_reports_precise_fallback(self):
        calls=[]
        def handler(req):
            calls.append(req)
            return httpx.Response(200,json={"choices":[{"finish_reason":"length","message":{"content":"Partial [S1]"}}]})
        original=httpx.AsyncClient
        with patch("repomind.app.httpx.AsyncClient",side_effect=lambda *a,**kw:original(transport=httpx.MockTransport(handler),trust_env=False)):
            result=self.c.post("/api/chat",json={"files":FILES,"question":"checkout","use_ai":True},headers={"X-Groq-Key":"mock"}).json()
        self.assertEqual(len(calls),2)
        self.assertEqual(result["generation_issue"],"truncated_response")
        self.assertEqual(result["generation"],"evidence-only")
    def test_upload_size_limit(self):
        response=self.c.post("/api/upload",content=b"x"*4_000_001)
        self.assertEqual(response.status_code,413)
    def test_semantic_adapter_fallback(self):
        with patch.dict("os.environ",{"GEMINI_API_KEY":""}):
            d=self.c.post("/api/chat",json={"files":FILES,"question":"checkout","use_semantic":True}).json()
        self.assertEqual(d["retrieval"],"BM25 + TF-IDF")
        self.assertTrue(d["warnings"])
    def test_public_repo_import_with_mocked_github(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr("example-sha/src/sample.py","def a():\n    return 1")
        sha="a"*40
        def handler(req):
            if req.url.host=="api.github.com" and req.url.path.endswith("/commits/main"):
                return httpx.Response(200,json={"sha":sha})
            if req.url.host=="api.github.com":
                return httpx.Response(200,json={"private":False,"default_branch":"main"})
            if req.url.host=="codeload.github.com":
                return httpx.Response(200,content=buf.getvalue())
            raise AssertionError("unexpected destination")
        original=httpx.AsyncClient
        def client(*a,**kw):
            return original(transport=httpx.MockTransport(handler),trust_env=False)
        with patch("repomind.app.httpx.AsyncClient",side_effect=client):
            d=self.c.post("/api/repository",json={"repository":"acme/example"})
        self.assertEqual(d.status_code,200)
        self.assertEqual(d.json()["commit"],sha)
        self.assertEqual(d.json()["files"][0]["path"],"src/sample.py")
    def test_semantic_provider_success_mock(self):
        with patch("repomind.app.semantic",new_callable=AsyncMock,return_value=[.3]*len(__import__("repomind.core",fromlist=["chunks_for"]).chunks_for(FILES))):
            d=self.c.post("/api/chat",json={"files":FILES,"question":"checkout","use_semantic":True},headers={"X-Gemini-Key":"mock"}).json()
        self.assertIn("Gemini embeddings",d["retrieval"])
    def test_invalid_body(self):
        self.assertEqual(self.c.post("/api/chat",json={"files":[],"question":"x"}).status_code,400)
    def test_length_cap(self):
        r=self.c.post("/api/chat",content=b"x"*1_500_001,headers={"Content-Type":"application/json"})
        self.assertEqual(r.status_code,413)
    def test_security_headers(self):
        r=self.c.get("/")
        self.assertEqual(r.status_code,200)
        self.assertIn("script-src 'self'",r.headers["Content-Security-Policy"])
        self.assertEqual(r.headers["Cache-Control"],"no-store")

if __name__=="__main__":unittest.main()
