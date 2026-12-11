"""Generate ontology/<domain>.ttl (OWL) and ontology/shapes/<domain>.shacl.ttl from ontology.py."""

from pathlib import Path

from graphrag_platform.ontology import DOMAINS

ROOT = Path(__file__).resolve().parents[1] / "ontology"


def owl(d) -> str:
    out = [f"@prefix {d.prefix}: <https://example.org/graphrag/{d.name}#> .",
           "@prefix owl: <http://www.w3.org/2002/07/owl#> .",
           "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .", "",
           f"<https://example.org/graphrag/{d.name}> a owl:Ontology ; owl:versionInfo \"1.0\" .", ""]
    for c, desc in d.classes.items():
        out.append(f'{d.prefix}:{c} a owl:Class ; rdfs:label "{c}" ; rdfs:comment "{desc}" .')
    out.append("")
    for r in d.relationships:
        dom = " ".join(f"{d.prefix}:{s}" for s in r.source.split("|"))
        rng = " ".join(f"{d.prefix}:{t}" for t in r.target.split("|"))
        dom = dom if " " not in dom else f"[ owl:unionOf ( {dom} ) ]"
        rng = rng if " " not in rng else f"[ owl:unionOf ( {rng} ) ]"
        out.append(f'{d.prefix}:{r.name} a owl:ObjectProperty ; rdfs:domain {dom} ; rdfs:range {rng} ; '
                   f'rdfs:comment "{r.description}" .')
    return "\n".join(out) + "\n"


def shacl(d) -> str:
    out = [f"@prefix {d.prefix}: <https://example.org/graphrag/{d.name}#> .",
           "@prefix sh: <http://www.w3.org/ns/shacl#> .",
           "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .", ""]
    for c in d.classes:
        out.append(f"{d.prefix}:{c}Shape a sh:NodeShape ; sh:targetClass {d.prefix}:{c} ;\n"
                   f"  sh:property [ sh:path {d.prefix}:id ; sh:minCount 1 ; sh:maxCount 1 ; sh:datatype xsd:string ] ;\n"
                   f"  sh:property [ sh:path {d.prefix}:tenant_id ; sh:minCount 1 ; sh:datatype xsd:string ] ;\n"
                   f"  sh:property [ sh:path {d.prefix}:name ; sh:minCount 1 ] ;\n"
                   f"  sh:property [ sh:path {d.prefix}:confidence ; sh:datatype xsd:double ; "
                   f"sh:minInclusive 0 ; sh:maxInclusive 1 ] .")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    (ROOT / "shapes").mkdir(parents=True, exist_ok=True)
    for d in DOMAINS.values():
        (ROOT / f"{d.name}.ttl").write_text(owl(d), encoding="utf-8")
        (ROOT / "shapes" / f"{d.name}.shacl.ttl").write_text(shacl(d), encoding="utf-8")
        print("wrote", d.name)
