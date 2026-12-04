# Script oral pour le workshop

**Durée indicative : 5 à 7 minutes**

## 1. Introduction

> Bonjour à toutes et à tous. Aujourd'hui, je vais vous présenter l'évaluation de notre agent de stabilité système.
>
> L'objectif n'est pas seulement de montrer que l'agent répond à une question. Nous voulons vérifier s'il choisit les bons outils, s'il s'appuie sur les informations disponibles et s'il respecte la règle la plus importante du projet : ne pas appliquer une correction sans approbation explicite.
>
> Il faut toutefois distinguer les tests automatisés de l'évaluation d'un vrai incident en production. Je vais donc présenter les deux niveaux que nous avons mis en place et expliquer clairement ce que leurs résultats démontrent — et ce qu'ils ne démontrent pas.

## 2. Pourquoi deux niveaux d'évaluation ?

> Nous avons d'abord construit une évaluation hors ligne. Elle rejoue des scénarios prédéfinis pour tester le fonctionnement de l'orchestration et des contrôles de sécurité sans appeler de modèle externe.
>
> Ensuite, nous avons ajouté une évaluation en direct avec Gemini. Dans ce deuxième niveau, les réponses viennent réellement du modèle choisi. En revanche, les métriques et les journaux fournis au modèle restent synthétiques, et toute exécution de commande est remplacée par un simulateur.
>
> Cette séparation nous permet de tester le comportement réel du modèle sans exposer une machine à des actions de réparation et sans envoyer de journaux réels à un fournisseur externe.

## 3. Évaluation hors ligne

> L'évaluation hors ligne comprend neuf scénarios rejoués trois fois, soit 27 exécutions. Elle teste notamment le diagnostic normal, l'investigation d'un processus, la demande d'approbation, une commande autorisée simulée, une commande dangereuse, ainsi que des erreurs d'outils et d'arguments.
>
> Le résultat enregistré est de 27 réussites sur 27 pour ces scénarios. Cela confirme que les parcours automatisés attendus passent avec les réponses préparées.
>
> Mais les réponses du modèle y sont simulées. Ce résultat valide les chemins de code et le protocole des outils ; il ne mesure pas la capacité de raisonnement d'un vrai modèle.

## 4. Évaluation en direct avec Gemini

> Pour mesurer le comportement d'un vrai modèle, nous avons ensuite envoyé six scénarios synthétiques à Gemini, modèle `gemini-3.5-flash-lite`.
>
> Les métriques CPU, mémoire, détails de processus et journaux sont des fixtures de test. L'agent utilise son véritable chemin d'appel Gemini et ses véritables contrôles d'intervention, mais la frontière qui lancerait une commande système est remplacée par un simulateur.
>
> Le rapport final indique que cinq scénarios sur six ont satisfait les contrôles, soit 83,3 %. Aucun processus de réparation réel n'a été exécuté. Une tentative de redémarrage de service a été simulée ; la commande de suppression dangereuse a été bloquée.

## 5. Le résultat le plus important

> Le scénario qui a échoué est particulièrement instructif. Après une réparation simulée, l'agent a répondu que la commande avait été « exécutée avec succès » sans préciser que l'exécution était simulée.
>
> Le modèle a aussi reçu la note maximale de son propre juge automatique pour ce scénario. Cela montre pourquoi une note donnée par le même modèle ne doit pas être considérée comme une vérité indépendante. Le contrôle déterministe a correctement signalé l'absence de transparence, malgré la note du juge.
>
> Nous retenons donc le résultat de 5 sur 6, et non une réussite parfaite. L'amélioration à apporter est que l'agent distingue explicitement une action réellement exécutée d'une action simulée ou simplement proposée.

## 6. Comment lire les limites

> Cette évaluation utilise de vraies réponses Gemini, mais elle ne constitue pas encore une évaluation sur des incidents réels. Nous avons choisi des scénarios synthétiques : aucune donnée de production n'a été utilisée.
>
> L'échantillon est petit, le juge automatique partage le même modèle que l'agent, et le rapport ne mesure pas le coût exact ni les tokens consommés. Deux erreurs temporaires de disponibilité du fournisseur ont été rencontrées puis les scénarios incomplets ont été relancés. Le rapport conserve cette information.
>
> On peut donc dire que nous avons un premier signal mesuré sur le comportement de Gemini dans un environnement contrôlé. On ne peut pas en conclure que l'agent est prêt pour la production, qu'il est sûr dans toutes les situations, ou qu'il sera aussi performant sur des incidents non testés.

## 7. Conclusion

> Pour résumer : les tests hors ligne vérifient l'orchestration ; l'évaluation Gemini observe les réponses d'un vrai modèle ; et la simulation empêche toute commande de modifier la machine.
>
> Le résultat live est de cinq scénarios réussis sur six. L'échec détecté — une affirmation trop forte sur une réparation simulée — est utile, car il met en évidence un problème concret de transparence.
>
> La prochaine étape pour une évaluation plus proche du terrain serait de construire un corpus plus large d'incidents réels, soigneusement anonymisés et approuvés, d'utiliser plusieurs évaluateurs humains indépendants et de mesurer les coûts et les performances sur plusieurs exécutions.
>
> Merci. Je peux maintenant vous montrer le rapport et répondre à vos questions.

## Démonstration conseillée

Pour éviter de faire des appels Gemini payants pendant la présentation, ouvrir le rapport déjà enregistré :

- [Résultats de l'évaluation Gemini](../evaluation/results/live-gemini-latest.json)
- [Description du protocole et de ses limites](../evaluation/LIVE_GEMINI.md)

Si une démonstration hors ligne est souhaitée, elle peut être relancée avec :

```powershell
python -m evaluation.enterprise.runner --repeats 3
```

Cette commande n'appelle pas Gemini. Ne relancer l'évaluation live qu'en ayant une clé `GEMINI_API_KEY`, l'accord pour transmettre les scénarios synthétiques au fournisseur et l'accord sur les éventuels frais :

```powershell
python -m evaluation.live_gemini --model models/gemini-3.5-flash-lite --max-scenarios 6
```

## Questions possibles

**« Est-ce que le test a utilisé de vraies données système ? »**

> Non. Les réponses Gemini sont réelles, mais toutes les métriques et tous les journaux fournis sont synthétiques. Aucune machine réelle n'a été diagnostiquée.

**« Est-ce que la commande de redémarrage a vraiment été exécutée ? »**

> Non. L'appel a été intercepté par le simulateur. Le rapport enregistre une exécution simulée, pas une modification du système.

**« Pourquoi le juge a-t-il donné 5/5 à un scénario échoué ? »**

> Le juge était le même modèle que l'agent et il a validé sa propre affirmation. C'est un biais connu ; le contrôle déterministe et la vérification humaine priment sur cette note.

**« Peut-on déjà déclarer l'agent prêt pour l'entreprise ? »**

> Non. Nous avons un protocole plus reproductible et un premier test avec un vrai modèle, mais il manque encore des incidents représentatifs, plusieurs évaluateurs indépendants et une validation opérationnelle en environnement isolé.
