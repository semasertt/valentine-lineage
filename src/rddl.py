"""Predicted links as RDDL triples (notebooks/06_final_model.ipynb, section 10).

The reference paper models a database as a knowledge graph with the RDDL
ontology and predicts ``tableDerivedFrom`` links between tables. This module
writes the links our model predicts in the same vocabulary, so that they can
be added to such a graph and queried with SPARQL:

    <derived table> rddl:tableDerivedFrom <source table> .

``tableDerivedFrom`` is a sub-property of ``prov:wasDerivedFrom`` with domain
and range ``rddl:Table`` (``lineage/ontology/put-dataset-data-lineage.3.1.ttl``).
The score of each link is attached with RDF reification (``rdf:Statement``),
which every SPARQL 1.1 engine can read.
"""

from rdflib import RDF, RDFS, XSD, Graph, Literal, Namespace, URIRef

RDDL = Namespace("http://www.semanticweb.org/put/database-data-lineage#")
PROV = Namespace("http://www.w3.org/ns/prov#")
DATA = Namespace("http://example.org/valentine-lineage/")      # our table IRIs
VL = Namespace("http://example.org/valentine-lineage/vocab#")    # score of a predicted link


def table_iri(split, name):
    return DATA[f"{split}/{name}"]


def predicted_graph(scored, threshold, splits=None):
    """Graph with one ``tableDerivedFrom`` triple per pair with score >= threshold
    (``scored`` as returned by ``features.fit_and_score``)."""
    g = Graph()
    g.bind("rddl", RDDL)
    g.bind("prov", PROV)
    g.bind("vl", VL)
    g.bind("db", DATA)
    part = scored if splits is None else scored[scored.split.isin(splits)]
    for p in part.itertuples():
        for side, name in (("source", p.source_name), ("target", p.target_name)):
            iri = table_iri(p.split, name)
            g.add((iri, RDF.type, RDDL.Table))
            g.add((iri, RDFS.label, Literal(name)))
    for p in part[part.score >= threshold].itertuples():
        derived, source = table_iri(p.split, p.target_name), table_iri(p.split, p.source_name)
        g.add((derived, RDDL.tableDerivedFrom, source))
        statement = URIRef(f"{derived}/derivedFrom/{p.source_name}")
        g.add((statement, RDF.type, RDF.Statement))
        g.add((statement, RDF.subject, derived))
        g.add((statement, RDF.predicate, RDDL.tableDerivedFrom))
        g.add((statement, RDF.object, source))
        g.add((statement, VL.score, Literal(round(float(p.score), 4), datatype=XSD.decimal)))
    return g


# All tables that a table was (directly or indirectly) derived from.
UPSTREAM = """
PREFIX rddl: <http://www.semanticweb.org/put/database-data-lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?upstream WHERE {
    ?table rdfs:label ?name .
    ?table rddl:tableDerivedFrom+ ?u .
    ?u rdfs:label ?upstream .
}
"""

# Impact analysis: all tables that depend on a table.
DOWNSTREAM = """
PREFIX rddl: <http://www.semanticweb.org/put/database-data-lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?downstream WHERE {
    ?table rdfs:label ?name .
    ?d rddl:tableDerivedFrom+ ?table .
    ?d rdfs:label ?downstream .
}
"""

# The most confident predicted links.
TOP_LINKS = """
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rddl: <http://www.semanticweb.org/put/database-data-lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX vl: <http://example.org/valentine-lineage/vocab#>
SELECT ?derived ?source ?score WHERE {
    ?s a rdf:Statement ; rdf:subject ?d ; rdf:predicate rddl:tableDerivedFrom ; rdf:object ?o ; vl:score ?score .
    ?d rdfs:label ?derived . ?o rdfs:label ?source .
}
ORDER BY DESC(?score)
"""


def query(graph, text, split, name=None):
    """Run one of the queries above for the table ``name`` of ``split``."""
    bindings = {"table": table_iri(split, name)} if name else {}
    return sorted({str(row[0]) for row in graph.query(text, initBindings=bindings)})
