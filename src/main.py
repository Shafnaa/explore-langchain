import os
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
from langchain_core.messages import HumanMessage

from langgraph.graph.state import CompiledStateGraph

from agent import build_graph

graph: CompiledStateGraph = None  # Initialized at startup


@asynccontextmanager
async def lifespan(app: FastAPI):
    global graph
    graph = await build_graph()
    yield


app = FastAPI(title="Research Agent API", lifespan=lifespan)


class ResearchRequest(BaseModel):
    topic: str


class ResearchResponse(BaseModel):
    task_id: str
    status: str


@app.post("/research", response_model=ResearchResponse)
async def start_research(request: ResearchRequest, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": task_id}}
    initial_state = {
        "topic": request.topic,
        "sections": [],
        "completed_sections": [],
        "final_report": "",
    }
    background_tasks.add_task(graph.ainvoke, initial_state, config)
    return ResearchResponse(task_id=task_id, status="started")


@app.get("/research/{task_id}")
async def get_research_status(task_id: str):
    config = {"configurable": {"thread_id": task_id}}
    state = await graph.aget_state(config)
    if state is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return {
        "task_id": task_id,
        "final_report": state.values.get("final_report", ""),
    }
