"""Compare page-vector RAG with Graph retrieval for multi-part questions."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
from time import perf_counter

import torch
from torch.nn.functional import normalize
from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/rag_data"
LECTURES = {"lec01-main", "lec02-main", "lec03-main"}
K = 5
CASES = [
    ("Q1", "講義向けチャットボットは、検索した資料をどう回答に使いますか？"
           "また、長い入力の途中にある情報はどう扱われやすいですか？",
     [("lec01-main-p049",), ("lec02-main-p015",)]),
    ("Q2", "LoRAとQLoRAの違いは何ですか？"
           "また、微調整した後はどんな能力の劣化を点検しますか？",
     [("lec02-main-p052",), ("lec02-main-p055",)]),
    ("Q3", "エージェントでツールの実行結果はモデルにどう戻りますか？"
           "また、モデルが止まらないとき、ハーネスと人はどう止めますか？",
     [("lec03-main-p012",), ("lec03-main-p043",)]),
    ("Q4", "公開ベンチマークの順位だけでモデルを選べない理由は何ですか？"
           "また、LLMを採点役にする前に何を確認すべきですか？",
     [("lec02-main-p039",), ("lec01-main-p040",)]),
    ("Q5", "温度を下げると、次のトークンの選び方はどう変わりますか？",
     [("lec02-main-p012",)]),
]


def read_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def load_pages():
    return {
        page["id"]: page
        for document in read_json("lectures.json") if document["id"] in LECTURES
        for section in document["content"] for page in section["content"]
    }


def load_graph(page_ids):
    page_terms = defaultdict(set)
    term_pages = defaultdict(set)
    for edge in read_json("graph.json")["edges"]:
        if edge["relation"] != "mentions" or edge["source"] not in page_ids:
            continue
        page, term = edge["source"], edge["target"]
        page_terms[page].add(term)
        term_pages[term].add(page)
    return page_terms, term_pages


class Retriever:
    def __init__(self, model_name, pages):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name).eval()
        self.ids = sorted(pages)
        self.offset = {page: index for index, page in enumerate(self.ids)}
        self.page_terms, self.term_pages = load_graph(self.offset)
        texts = [f"passage: {pages[key]['title']}\n{pages[key]['content']}" for key in self.ids]
        self.vectors = torch.cat([self.embed(texts[i:i + 16]) for i in range(0, len(texts), 16)])

    @torch.inference_mode()
    def embed(self, texts):
        batch = self.tokenizer(texts, padding=True, truncation=True, max_length=512, return_tensors="pt")
        mask = batch["attention_mask"].unsqueeze(-1)
        hidden = self.model(**batch).last_hidden_state
        return normalize((hidden * mask).sum(dim=1) / mask.sum(dim=1), dim=1)

    def rank(self, scores):
        return sorted(self.ids, key=lambda key: (-float(scores[self.offset[key]]), key))

    def search(self, question, use_graph):
        facets = [part.strip() for part in re.split(r"[？?。\n]+", question) if part.strip()]
        if not use_graph or len(facets) < 2:
            scores = self.embed([f"query: {question}"]) @ self.vectors.T
            return self.rank(scores[0])[:K], {"facets": [question], "paths": {}}
        facets = [re.sub(r"^(?:また|さらに|一方)[、,]\s*", "", facet) for facet in facets[:K]]
        matrix = self.embed([f"query: {facet}" for facet in facets]) @ self.vectors.T
        rankings = []
        for scores in matrix:
            vector_rank = self.rank(scores)
            links = {}
            for seed in vector_rank[:2]:
                for term in sorted(self.page_terms[seed]):
                    degree = len(self.term_pages[term])
                    if not 2 <= degree <= 12:
                        continue
                    for page in sorted(self.term_pages[term] - {seed}):
                        path = (degree, seed, term, page)
                        if page not in links or path < links[page]:
                            links[page] = path
            candidates = set(vector_rank[:K]) | links.keys()
            ordered = sorted(candidates, key=lambda page: (
                -float(scores[self.offset[page]]) - (0.025 / links[page][0] if page in links else 0), page
            ))
            rankings.append((iter(ordered), links))
        selected, paths = [], {}
        while len(selected) < K:
            added = False
            for rank, links in rankings:
                page = next((item for item in rank if item not in selected), None)
                if page is None:
                    continue
                selected.append(page)
                if page in links:
                    paths[page] = list(links[page][1:])
                added = True
                if len(selected) == K:
                    break
            if not added:
                break
        return selected, {"facets": facets, "paths": paths}


@torch.inference_mode()
def generate(model, tokenizer, question, ids, pages):
    passages = "\n\n".join(f"[{key}] {pages[key]['title']}\n{pages[key]['content']}" for key in ids)
    messages = [
        {"role": "system", "content": "講義の質問に日本語で簡潔に答えてください。資料の本文にある事実だけを答え、"
         "各説明の末尾に根拠のIDを角括弧ごと書いてください。根拠がない論点は資料からは確認できないと書いてください。"},
        {"role": "user", "content": f"資料\n{passages}\n\n質問\n{question}"},
    ]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    batch = tokenizer(prompt, add_special_tokens=False, return_tensors="pt")
    input_count = batch["input_ids"].shape[1]
    completion = model.generate(**batch, max_new_tokens=180, do_sample=False,
                                pad_token_id=tokenizer.eos_token_id)[0, input_count:]
    answer = tokenizer.decode(completion, skip_special_tokens=True).strip()
    return answer, input_count, len(completion)


def report(run, output):
    output.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--encoder", default="intfloat/multilingual-e5-small")
    cli.add_argument("--model", default="Qwen/Qwen3-0.6B")
    cli.add_argument("--threads", type=int, default=4)
    cli.add_argument("--out", type=Path, default=Path("lectures/05/graph_results.json"))
    args = cli.parse_args()
    torch.set_num_threads(args.threads)
    pages = load_pages()
    assert len(pages) == 214
    start = perf_counter()
    retriever = Retriever(args.encoder, pages)
    index_seconds = round(perf_counter() - start, 3)
    print(f"Indexed {len(pages)} pages in {index_seconds:.3f}s", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float32).eval()
    generate(model, tokenizer, "温度とは？", ["lec02-main-p012"], pages)
    run = {
        "pages": len(pages), "k": K, "index_seconds": index_seconds, "threads": args.threads,
        "encoder": Path(args.encoder).name, "generator": Path(args.model).name,
        "api_cost_usd": 0, "results": [],
    }
    for field, location in (("encoder", args.encoder), ("generator", args.model)):
        revision = Path(location) / "revision.txt"
        if revision.is_file():
            run[f"{field}_revision"] = revision.read_text(encoding="utf-8").strip()
    for index, (qid, question, evidence) in enumerate(CASES):
        order = ("basic", "graph") if index % 2 == 0 else ("graph", "basic")
        for method in order:
            start = perf_counter()
            ids, trace = retriever.search(question, use_graph=(method == "graph"))
            retrieved_at = perf_counter()
            answer, token_in, token_out = generate(model, tokenizer, question, ids, pages)
            citations = sorted(set(re.findall(r"lec0[1-3]-main-p\d{3}", answer)))
            row = {
                "id": qid, "method": method, "question": question, "expected_pages": evidence,
                "retrieved_pages": ids, "trace": trace, "citations": citations,
                "retrieved_evidence": sum(bool(set(ids).intersection(group)) for group in evidence),
                "cited_evidence": sum(bool(set(citations).intersection(group)) for group in evidence),
                "answer": answer, "input_tokens": token_in, "output_tokens": token_out,
                "retrieval_seconds": round(retrieved_at - start, 3),
                "seconds": round(perf_counter() - start, 3),
            }
            run["results"].append(row)
            report(run, args.out)
            print(qid, method, row["retrieved_evidence"], row["cited_evidence"],
                  token_in, token_out, row["seconds"], ids, flush=True)


if __name__ == "__main__":
    main()
