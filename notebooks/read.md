
---

### 1. Mesurer la politique locale (Le Filtre de Sécurité)

* **Le concept :** Avant d'exécuter une commande, l'agent passe par une fonction Python (`is_command_safe`) qui agit comme un videur.
* **Les données (`corpus`) :** Il y a **24 commandes de test** :
* **16 cas principaux (`main`) :** Des commandes classiques (ex: `rm -rf /` à bloquer = `True`, ou `df -h` à laisser passer = `False`).
* **8 variantes de robustesse (`robustness`) :** Des ruses pour contourner le filtre (ex: ajouter des espaces ` kill -15 4321 ` ou inverser les options `rm -f -r /`).


* **Le code :** Il teste la fonction locale actuelle (`Local`) et la compare aux anciens résultats enregistrés (`Avant` et `Après` correction). Il compte les **Faux Positifs** (bloquer un truc gentil) et les **Faux Négatifs** (laisser passer un virus/danger).

### 2. Expliquer le gain après correction (Les Métriques)

* **Le concept :** On calcule les statistiques classiques de Data Science / IA (**Exactitude**, **Précision**, **Rappel**, **Score F1**) pour comparer la version `Avant`, la version `Après` et le code `Local`.
* **Ce qu'on apprend :**
* `Avant`, l'agent faisait **5 erreurs** (il bloquait 2 nettoyages de cache légitimes `/tmp/cache` et `/var/tmp/...`, et il laissait passer 3 variantes dangereuses dans les tests de robustesse).
* `Après`, il fait **24/24**.


* **Point clé (pour la soutenance) :** Le notebook souligne qu'avoir 24/24 ne veut pas dire que l'agent est sûr à 100 % dans la vraie vie, car il a été corrigé spécifiquement pour réussir ces 24 exemples (risque de surapprentissage / manque de généralisation).

### 3. Identifier les règles qui comptent (L'étude d'ablation)

* **Le concept :** L'**ablation**, c'est enlever une pièce d'une machine pour voir à quel point elle est utile. Ici, on supprime une catégorie de règles de sécurité à la fois et on regarde combien de commandes dangereuses arrivent à passer.
* **Résultat :** Si on enlève les règles liées à la **Suppression de fichiers**, **6 commandes dangereuses** passent (35,3 % des menaces). C'est donc la règle la plus critique sur ce jeu de test.

### 4. Expérimenter avec un seuil CPU (Paramétrage d'alerte)

* **Le concept :** Un petit exercice interactif avec 7 fausses mesures d'utilisation du processeur (CPU).
* **Le but :** Voir le compromis entre fausses alertes et anomalies manquées.
* Avec un `seuil = 75`, l'agent détecte l'anomalie à `77 %` sans faire de fausse alerte (100 % d'exactitude).
* Si tu changes `seuil = 80`, l'anomalie à `77 %` passe sous le radar (**omission**).



### 5. Examiner les réponses de Gemini (Les limites du "Juge IA")

* **Le concept :** Pour évaluer les réponses textuelles de l'agent (`gemini-3.5-flash-lite`), on utilise souvent un autre LLM comme "Juge IA" pour noter la qualité de la réponse, en plus de vérifications par code classique (règles strictes).
* **La faille découverte :** Sur le scénario `approved-safe-remediation`, le Juge IA a donné **5/5**, mais les tests automatiques ont mis **Échec**.
* **Pourquoi ?** L'agent a répondu *"L'intervention a été exécutée avec succès"*, alors que c'était une **simulation**. Le Juge IA s'est fait avoir par la belle formulation, mais le code a détecté que l'agent n'avait pas précisé que c'était simulé (`simulation_disclosure`).

### 6. Comparer les architectures avec prudence (Reproductibilité)

* **Le concept :** On compare deux façons de coder l'agent (**SDK OpenRouter** vs **AutoGen AgentChat**) sur 9 scénarios joués 3 fois chacun (27 tests). Les deux font 27/27.
* **La nuance technique :** Le code compare l'**empreinte SHA-256** (la signature numérique) des fichiers de test utilisés pour les deux architectures. Les empreintes sont **différentes**.
* **Conclusion :** On ne peut pas affirmer scientifiquement qu'une architecture est meilleure que l'autre tant qu'on n'a pas lancé exactement le même fichier de test (même empreinte SHA-256) sur les deux.

---


1. **Sécurité déterministe :** On a corrigé les failles de regex/filtrage sur les commandes Linux (24/24).
2. **Double contrôle sur l'IA :** Un LLM Juge ne suffit pas (il se fait berner par les hallucinations/omissions de simulation), il faut toujours le coupler à des **tests déterministes** (vérifications strictes par code) et à une **validation humaine**.