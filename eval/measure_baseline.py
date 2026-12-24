#!/usr/bin/env python3
"""
Baseline measurement script for RepoMind V1.
Measures retrieval quality and latency on the CartPilot demo.

Usage:
    python eval/measure_baseline.py

Output:
    JSON file with baseline metrics for comparison with V2.
"""

import json
import time
from pathlib import Path

# Import V1 functions
from repomind.core import chunks_for, rank
from repomind.demo import FILES


def measure_retrieval():
    """Measure retrieval quality on baseline questions."""
    questions_path = Path(__file__).parent / "baseline_questions.json"
    with open(questions_path) as f:
        eval_data = json.load(f)
    
    questions = eval_data["questions"]
    chunks = chunks_for(FILES)
    
    results = []
    total_time = 0
    
    for q_data in questions:
        if not q_data["answerable"] or q_data["answerable"] == "partial":
            continue  # Skip unanswerable for retrieval metrics
        
        question = q_data["question"]
        gold_passages = set(q_data["gold_passages"])
        
        start = time.time()
        retrieved = rank(chunks, question, limit=10)
        elapsed = time.time() - start
        total_time += elapsed
        
        retrieved_paths = [c["path"] for c in retrieved]
        
        # Calculate recall@k
        recall_at_3 = len(gold_passages & set(retrieved_paths[:3])) / len(gold_passages) if gold_passages else 0
        recall_at_5 = len(gold_passages & set(retrieved_paths[:5])) / len(gold_passages) if gold_passages else 0
        recall_at_10 = len(gold_passages & set(retrieved_paths[:10])) / len(gold_passages) if gold_passages else 0
        
        # MRR (mean reciprocal rank)
        mrr = 0
        for idx, path in enumerate(retrieved_paths, 1):
            if path in gold_passages:
                mrr = 1.0 / idx
                break
        
        results.append({
            "id": q_data["id"],
            "question": question,
            "category": q_data["category"],
            "recall_at_3": recall_at_3,
            "recall_at_5": recall_at_5,
            "recall_at_10": recall_at_10,
            "mrr": mrr,
            "latency_ms": elapsed * 1000,
            "retrieved_paths": retrieved_paths[:5]  # Top 5 for inspection
        })
    
    # Aggregate metrics
    n = len(results)
    avg_recall_3 = sum(r["recall_at_3"] for r in results) / n
    avg_recall_5 = sum(r["recall_at_5"] for r in results) / n
    avg_recall_10 = sum(r["recall_at_10"] for r in results) / n
    avg_mrr = sum(r["mrr"] for r in results) / n
    avg_latency = total_time / n * 1000
    
    baseline = {
        "version": "V1",
        "date": "2026-12-24",
        "phase": "P0",
        "retrieval_method": "BM25 + TF-IDF",
        "dataset": "CartPilot demo (baseline_questions.json)",
        "num_questions": n,
        "metrics": {
            "recall_at_3": round(avg_recall_3, 3),
            "recall_at_5": round(avg_recall_5, 3),
            "recall_at_10": round(avg_recall_10, 3),
            "mrr_at_10": round(avg_mrr, 3),
            "avg_latency_ms": round(avg_latency, 2)
        },
        "per_question_results": results,
        "notes": [
            "V1 uses BM25 + TF-IDF lexical retrieval only",
            "No dense embeddings in baseline",
            "Measurements on local machine; latency varies by hardware",
            "Demo dataset is small (6 files); real-world repos will differ"
        ]
    }
    
    return baseline


def main():
    print("Measuring V1 baseline retrieval quality...")
    baseline = measure_retrieval()
    
    output_path = Path(__file__).parent / "v1_baseline_results.json"
    with open(output_path, "w") as f:
        json.dump(baseline, f, indent=2)
    
    print(f"\n✓ Baseline results saved to {output_path}")
    print(f"\nSummary:")
    print(f"  Recall@3:  {baseline['metrics']['recall_at_3']}")
    print(f"  Recall@5:  {baseline['metrics']['recall_at_5']}")
    print(f"  Recall@10: {baseline['metrics']['recall_at_10']}")
    print(f"  MRR@10:    {baseline['metrics']['mrr_at_10']}")
    print(f"  Latency:   {baseline['metrics']['avg_latency_ms']:.2f} ms")
    print(f"\nCompare V2 results against these metrics in P4.")


if __name__ == "__main__":
    main()
