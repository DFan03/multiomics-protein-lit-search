"""Diagnose which query concept block each known item fails in PubMed (IDs/counts only)."""
import csv, json, time, urllib.parse, urllib.request
blocks = {
 "PROT": '(proteom* OR "protein abundance" OR "protein expression" OR "surface protein" OR "surface proteins" OR ADT OR "antibody-derived tag" OR CITE-seq OR proteogenom*)',
 "PRED": '(predict* OR imput* OR infer*)',
 "RNA": '(transcriptom* OR mRNA OR "RNA-seq" OR scRNA-seq OR "single-cell" OR "gene expression")',
 "LIN": '(linear OR ridge OR lasso OR "elastic net" OR "partial least squares" OR PLS OR "Linear Models"[Mesh])',
 "ML": '("machine learning" OR "deep learning" OR "neural network" OR "neural networks" OR "random forest" OR "gradient boosting" OR boosting OR XGBoost OR "Machine Learning"[Mesh] OR "Deep Learning"[Mesh])',
 "CMP": '(benchmark* OR compar* OR evaluat* OR versus OR baseline* OR outperform*)',
 "MULTI": '(multi-omics OR multiomics OR multimodal OR "multi-modal" OR "cross-omics")',
 "LOOP": '("Bayesian optimization" OR "Bayesian optimisation" OR "active learning" OR "closed-loop" OR "self-driving" OR iterative OR "design-build-test-learn" OR DBTL OR "machine learning-guided")',
 "BIO2": '(protein OR enzyme OR "cell culture" OR bioprocess OR medium OR media OR CHO OR "Chinese hamster ovary" OR titer OR titre)',
}
def n(q):
    for _ in range(3):
        try:
            d = json.load(urllib.request.urlopen("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&term=" + urllib.parse.quote(q), timeout=25)); time.sleep(0.4)
            return int(d["esearchresult"].get("count", 0))
        except Exception: time.sleep(2)
    return -1
rows = [r for r in csv.DictReader(open("handoff/bridge/queries/known_item_test_run1.tsv"), delimiter="\t") if r["pmid"].isdigit() and r["counted"] == "yes" and r["captured"] == "no"]
print("item\tblocks_FAILED")
for r in rows:
    use = ["PROT","PRED","RNA","LIN","ML","CMP","MULTI"] if r["branch"] == "1" else ["LOOP","BIO2","ML","CMP"]
    fail = [b for b in use if n(f"{r['pmid']}[uid] AND {blocks[b]}") == 0]
    print(r["citekey"], "\t", ",".join(fail) or "-")
