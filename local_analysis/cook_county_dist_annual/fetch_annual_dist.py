import requests, time, zipfile, os

# Get exact list of all Final Annual Disturbance layers (1999-2025)
r = requests.get('https://lfps.usgs.gov/api/products', timeout=30)
prods = r.json().get('products', [])
dist_layers = [p['layerName'] for p in prods if p.get('productName') == 'Final Annual Disturbance' and p.get('conus')]

def year_from_layer(name):
    yy = int(name.split('Dist')[-1])
    return 1900 + yy if yy >= 90 else 2000 + yy

dist_layers = sorted(dist_layers, key=year_from_layer)
print(f"Found {len(dist_layers)} annual disturbance layers:", dist_layers[0], "..", dist_layers[-1])

# Split into 3 batches of 9 layers so LFPS jobs stay fast and reliable
batches = [dist_layers[i:i+9] for i in range(0, len(dist_layers), 9)]
aoi = '-91.02 47.52 -89.49 48.20'

jobs = []
for idx, batch in enumerate(batches, 1):
    params = {
        'Email': 'analyst@example.com',
        'Layer_List': ';'.join(batch),
        'Area_of_Interest': aoi,
        'Output_Projection': '5070'
    }
    sr = requests.get('https://lfps.usgs.gov/api/job/submit', params=params, timeout=30)
    jid = sr.json().get('jobId')
    print(f"Batch {idx} ({len(batch)} layers: {batch[0]}..{batch[-1]}) -> jobId={jid}")
    jobs.append((idx, jid, batch))

# Poll all jobs until done
done = set()
for tick in range(120):
    if len(done) == len(jobs):
        break
    for idx, jid, batch in jobs:
        if idx in done:
            continue
        st_resp = requests.get(f'https://lfps.usgs.gov/api/job/status?JobId={jid}', timeout=30).json()
        st = st_resp.get('status')
        if st == 'Succeeded':
            dl_url = st_resp.get('outputFile')
            zpath = f'local_analysis/cook_county_dist_annual/batch_{idx}.zip'
            print(f"Batch {idx} Succeeded! Downloading {dl_url}")
            with requests.get(dl_url, stream=True, timeout=180) as dr:
                dr.raise_for_status()
                with open(zpath, 'wb') as f:
                    for chunk in dr.iter_content(chunk_size=1024*1024):
                        f.write(chunk)
            out_dir = f'local_analysis/cook_county_dist_annual/batch_{idx}'
            with zipfile.ZipFile(zpath, 'r') as zf:
                zf.extractall(out_dir)
                print(f"Batch {idx} extracted:", [n for n in zf.namelist() if n.endswith('.tif')])
            done.add(idx)
        elif st in ('Failed', 'Canceled'):
            print(f"Batch {idx} FAILED:", st_resp)
            done.add(idx)
    if len(done) < len(jobs):
        time.sleep(5)
print("All batches finished.")
