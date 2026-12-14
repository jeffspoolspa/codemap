#!/usr/bin/env python3
"""Query the model with DuckDB. Tables: elements, relations (loaded from map/model/*.jsonl).
  python3 tools/mapper.model/q.py "select level, count(*) from elements group by 1"
  python3 tools/mapper.model/q.py -f some.sql
"""
import sys, duckdb, os
con = duckdb.connect()
con.execute("create table elements as select * from read_json_auto('map/model/elements.jsonl', union_by_name=true, sample_size=-1)")
con.execute("create table relations as select * from read_json_auto('map/model/relations.jsonl', union_by_name=true, sample_size=-1)")
sql = open(sys.argv[2]).read() if sys.argv[1] == '-f' else sys.argv[1]
print(con.sql(sql))
