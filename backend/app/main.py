from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic_settings import BaseSettings, SettingsConfigDict

from .llm import GeminiRunner
from .models import Run, RunRequest, Suite
from .runner import execute_run, list_runs, load_prices, load_run, load_suites, save_run

BASE = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    gemini_api_key: str = ""
    judge_model: str = "gemini-3.5-flash"
    models: list[str] = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
    suites_dir: Path = BASE / "suites"
    runs_dir: Path = BASE / "data" / "runs"
    prices_file: Path = BASE / "prices.json"
    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
app = FastAPI(title="PromptBench", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])


@lru_cache
def get_llm() -> GeminiRunner:
    return GeminiRunner(settings.gemini_api_key, settings.judge_model)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config(cfg: Settings = Depends(get_settings)):
    return {"models": cfg.models, "judge_model": cfg.judge_model}


@app.get("/api/suites", response_model=list[Suite])
def suites(cfg: Settings = Depends(get_settings)):
    return sorted(load_suites(cfg.suites_dir).values(), key=lambda s: s.name)


@app.post("/api/runs", response_model=Run)
def create_run(req: RunRequest, llm=Depends(get_llm), cfg: Settings = Depends(get_settings)):
    suite = load_suites(cfg.suites_dir).get(req.suite_id)
    if suite is None:
        raise HTTPException(404, "Suite not found.")
    unknown = [m for m in req.models if m not in cfg.models]
    if unknown:
        raise HTTPException(400, f"Unknown model(s): {', '.join(unknown)}")
    names = [v.name for v in req.variants]
    if len(set(names)) != len(names):
        raise HTTPException(400, "Each prompt variant needs a different name.")

    run = execute_run(llm, suite, req, load_prices(cfg.prices_file))
    save_run(run, cfg.runs_dir)
    return run


@app.get("/api/runs")
def runs(cfg: Settings = Depends(get_settings)):
    return list_runs(cfg.runs_dir)


@app.get("/api/runs/{run_id}", response_model=Run)
def get_run(run_id: str, cfg: Settings = Depends(get_settings)):
    run = load_run(run_id, cfg.runs_dir)
    if run is None:
        raise HTTPException(404, "Run not found.")
    return run
