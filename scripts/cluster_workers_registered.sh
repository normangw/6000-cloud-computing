#!/bin/bash
# Prints how many workers the local master sees and their states (no addresses).
IP=$(hostname -I | awk '{print $1}')
curl -s -m 5 "http://$IP:8080/json/" | python3 -I -c "import json,sys; d=json.load(sys.stdin); print('workers:', len(d['workers']), [w['state'] for w in d['workers']], 'cores', d.get('cores'), 'memory_MB', d.get('memory'))"
