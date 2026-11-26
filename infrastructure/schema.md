# Schéma de l'installation RoadSense

Bureau unique de 8 personnes. Tous les équipements sont détaillés dans [parc_informatique.xlsx](parc_informatique.xlsx).
Une version image est disponible : [schema.png](schema.png) (même contenu, générée avec `python -m scripts.draw_schema`).

```mermaid
flowchart TB
    internet(("Internet<br/>fibre Orange Pro"))
    clients["Clients B2B<br/>(constructeurs, équipementiers)<br/>appels API de test"]

    subgraph bureau["Bureau RoadSense"]
        box["Box Orange Livebox Pro<br/>routeur + pare-feu"]
        switch["Switch Ubiquiti USW-Lite-16-PoE<br/>16 ports Gigabit, 8 PoE"]
        wifi["Borne Wi-Fi Ubiquiti U7 Pro<br/>(alimentée en PoE)"]
        imprimante["Imprimante HP Color LaserJet<br/>Pro MFP 4302fdw"]

        subgraph postes["Postes de travail (Wi-Fi ou câble)"]
            ml["3 x ThinkPad P14s Gen 5<br/>ingénieurs ML<br/>+ 6 écrans Dell P2725H"]
            dev["3 x ThinkPad T14 Gen 5<br/>développeurs + DevOps<br/>+ 3 écrans Dell P2725H"]
            dir["2 x MacBook Air M4<br/>direction + commercial<br/>+ 2 écrans Dell P2725H"]
        end

        subgraph baie["Baie serveurs (24 h/24)"]
            onduleur["Onduleur APC Smart-UPS 1500"]
            gpu["Serveur GPU d'entraînement<br/>Lenovo ThinkStation P5<br/>RTX 4000 Ada"]
            api["Serveur API + site<br/>Dell PowerEdge R660xs<br/>(FastAPI + modèle RoadSense)"]
            nas["NAS Synology DS923+<br/>4 x 8 To (datasets, sauvegardes)"]
        end
    end

    internet --- box
    clients -. "HTTPS" .-> internet
    box --- switch
    switch -- "PoE" --- wifi
    switch --- imprimante
    switch --- gpu
    switch --- api
    switch --- nas
    wifi -. "Wi-Fi" .- ml
    wifi -. "Wi-Fi" .- dev
    wifi -. "Wi-Fi" .- dir
    onduleur ==> gpu
    onduleur ==> api
    onduleur ==> nas
    onduleur ==> switch
    onduleur ==> box
    gpu -- "modèles entraînés" --> api
    nas -- "datasets" --> gpu
```

## Flux principaux

1. **Entraînement** : les ingénieurs ML lancent les entraînements sur le serveur GPU, qui lit les datasets sur le NAS.
2. **Mise en production** : le modèle entraîné (`models/roadsense_cnn.pt`) est copié sur le serveur API.
3. **Clients** : les clients B2B appellent l'API de classification via Internet, pour leurs phases de test et de validation. En production, le modèle est embarqué dans le véhicule et ne passe pas par nos serveurs.
4. **Sauvegardes** : le NAS sauvegarde les postes, le code et les modèles.
5. **Alimentation** : l'onduleur protège la baie (serveurs, NAS) et le réseau (box, switch).
