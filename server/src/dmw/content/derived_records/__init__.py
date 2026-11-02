"""Derived records: data a tool made for each document version of a corpus, such as the
corpus's vectors, kept by the server as opaque bytes, regenerable and outside the project
checkpoint (workflow design 0.4, "Embed the corpus").

`model` holds the record, its identity and the complete set; `upload_lines` reads the
uploaded file a `derived_records` output names. The service is
`content/services/corpus/derived_records.py`, the store `persistence/derived_records_mongo.py`.
"""
