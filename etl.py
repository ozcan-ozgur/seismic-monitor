import requests
import pandas as pd
from sqlalchemy import create_engine, text
from config import DB_URL

URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"

def extract(url):
    response = requests.get(url,timeout=30)
    response.raise_for_status()
    return response.json()


def transform(data):
    features = data['features']

    rows = []
    for feature in features:
        props = feature['properties']
        coords = feature['geometry']['coordinates']
        rows.append({
            'id': feature['id'],
            'magnitude': props['mag'],
            'place': props['place'],
            'alert': props['alert'],
            'time': props['time'],
            'felt': props['felt'],
            'cdi': props['cdi'],
            'status': props['status'],
            'tsunami': props['tsunami'],
            'sig': props['sig'],
            'type': props['type'],
            'types': props['types'],
            'latitude': coords[1],
            'longitude': coords[0],
            'depth': coords[2]
        })
    datafr = pd.DataFrame(data=rows)
    datafr['time'] = pd.to_datetime(datafr['time'],unit='ms')
    return datafr

def load(dataframe):
    engine = create_engine(DB_URL)

    create_sql = text("""
    CREATE TABLE IF NOT EXISTS earthquakes (
    id TEXT PRIMARY KEY,
    magnitude DOUBLE PRECISION,
    place TEXT,
    alert TEXT,
    time TIMESTAMP,
    felt DOUBLE PRECISION,
    cdi DOUBLE PRECISION,
    status TEXT,
    tsunami INTEGER,
    sig INTEGER,
    type TEXT,
    types TEXT,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    depth DOUBLE PRECISION
    )
""")

    insert_sql = text("""
    INSERT INTO earthquakes (id, magnitude, place, 
                            alert, time, felt, cdi, status, tsunami, sig, 
                            type, types,latitude, longitude, depth)
    VALUES (:id, :magnitude, :place, 
            :alert, :time, :felt, :cdi, :status, :tsunami, :sig, 
            :type, :types,:latitude, :longitude, :depth)
    ON CONFLICT (id) DO UPDATE SET
         magnitude = EXCLUDED.magnitude,
            place = EXCLUDED.place,
            alert = EXCLUDED.alert,
            time = EXCLUDED.time,
            felt = EXCLUDED.felt,
            cdi = EXCLUDED.cdi,
            status = EXCLUDED.status,
            tsunami = EXCLUDED.tsunami,
            sig = EXCLUDED.sig,
            latitude = EXCLUDED.latitude,
            longitude = EXCLUDED.longitude,
            depth = EXCLUDED.depth
    """)

    dataframe = dataframe.astype(object).where(dataframe.notnull(), None)
    rows = dataframe.to_dict(orient='records')

    with engine.begin() as conn:
        conn.execute(create_sql)
        conn.execute(insert_sql,rows)

    print(f'{len(rows)} rows inserted/updated.')



if __name__ == "__main__":
    data = extract(URL)
    df = transform(data)
    load(df)




