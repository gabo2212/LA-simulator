# POC Chatbot Conversationnel avec Amazon Lex, AWS Lambda et Twilio

## 1. Presentation du scenario choisi

Le scenario choisi est un chatbot humoristique nomme **Downtown NPC Dialogue Simulator**. L'utilisateur envoie un mot-cle par SMS, comme `rent`, `bus` ou `pigeon`, et le chatbot retourne une reponse humoristique provenant d'un fichier CSV. Le but principal du projet est de demontrer l'integration entre Amazon Lex V2, AWS Lambda, un fichier CSV stocke dans S3 et Twilio.

## 2. Architecture du POC

L'architecture principale respecte le fonctionnement demande dans le laboratoire :

```text
Utilisateur
   -> SMS avec Twilio
   -> Canal Twilio connecte a Amazon Lex
   -> Amazon Lex V2
   -> AWS Lambda
   -> Fichier CSV dans S3
   -> Reponse retournee a Twilio
   -> Utilisateur recoit le SMS
```

Cette architecture permet de verifier que le chatbot recoit une question, detecte une intention, extrait un mot-cle, appelle Lambda, cherche dans un CSV et retourne une reponse.

## 3. Explication du fichier CSV

Le fichier utilise pour la base de connaissances est `downtown_npc_dialogue.csv`. Il contient plus de 20 lignes fictives.

Colonnes :

```text
id, categorie, question, mot_cle, reponse
```

La colonne `mot_cle` permet a Lambda de chercher rapidement la bonne reponse. La colonne `reponse` contient le texte retourne par le chatbot.

Exemples :

```text
mot_cle=hello -> YOU AGAIN. I warned the pigeons about you.
mot_cle=rent -> Rent is so high even my cardboard box needs a co-signer.
mot_cle=pigeon -> That pigeon owes me twenty dollars and he knows what he did.
```

## 4. Prompt utilise pour generer le CSV

Le prompt complet est fourni dans `docs/chatgpt_prompt.txt`. Il demande de generer un CSV fictif pour un chatbot nomme Downtown NPC Dialogue Simulator, avec des reponses humoristiques, courtes, inoffensives et faciles a rechercher.

## 5. Description des intentions Amazon Lex

Le bot Amazon Lex V2 s'appelle `DowntownNPCBot`.

Intentions configurees :

```text
GreetingIntent
DialogueTopicIntent
HelpIntent
```

Chaque intention contient au moins cinq phrases d'entrainement. L'intention principale, `DialogueTopicIntent`, accepte des phrases comme `bus`, `tell me about bus`, `what about rent`, `say something about pigeon` et `talk about wifi`.

## 6. Description des slots utilises

Le slot principal s'appelle `motCle`.

```text
Nom du slot : motCle
Type : AMAZON.AlphaNumeric
```

Ce slot recupere le mot important envoye par l'utilisateur. Par exemple, si l'utilisateur ecrit `what about bus`, le slot peut recuperer `bus`.

## 7. Role de Lambda

La fonction AWS Lambda contient la logique du chatbot. Elle recoit l'evenement envoye par Lex, recupere le texte de l'utilisateur et les valeurs des slots, puis lit le fichier `downtown_npc_dialogue.csv` dans Amazon S3.

Lambda normalise le texte, cherche une correspondance exacte dans `mot_cle`, cherche ensuite une correspondance partielle, puis compare avec le texte de la colonne `question`. Si aucune ligne ne correspond, Lambda retourne la reponse par defaut du CSV.

## 8. Integration Twilio

Twilio est utilise comme canal externe SMS. L'utilisateur envoie un message texte a Twilio. Twilio transmet le message a Amazon Lex. Lex appelle Lambda, Lambda cherche la reponse dans le CSV, puis la reponse est retournee a l'utilisateur par SMS.

## 9. Resultats des tests

Tests directs dans Amazon Lex :

| Test | Message | Resultat attendu |
| --- | --- | --- |
| 1 | hello | YOU AGAIN. I warned the pigeons about you. |
| 2 | rent | Rent is so high even my cardboard box needs a co-signer. |
| 3 | pigeon | That pigeon owes me twenty dollars and he knows what he did. |
| 4 | bus | The bus is not late. It is hiding from me personally. |
| 5 | random unknown thing | I do not understand you. Ask the pigeon council. |

Tests SMS avec Twilio :

| Test | SMS envoye | Reponse attendue |
| --- | --- | --- |
| 1 | hello | YOU AGAIN. I warned the pigeons about you. |
| 2 | rent | Rent is so high even my cardboard box needs a co-signer. |
| 3 | pigeon | That pigeon owes me twenty dollars and he knows what he did. |

Les reponses correspondent aux lignes du fichier CSV, ce qui demontre que Lambda utilise bien la base de connaissances.

## 10. Limites du POC

Le chatbot reste volontairement simple. Il fonctionne surtout avec des mots-cles et des phrases courtes. Il ne comprend pas toutes les formulations possibles et ne conserve pas un long contexte de conversation.

Le systeme utilise des donnees fictives et ne doit pas etre utilise pour collecter des informations personnelles ou sensibles.

## 11. Ameliorations possibles

Une amelioration optionnelle du projet est l'ajout d'un mode `Downtown NPC` generatif. Contrairement au fonctionnement principal, qui reste base sur Amazon Lex, AWS Lambda et un fichier CSV, cette extension utilise l'API Grok de xAI seulement pour generer des dialogues humoristiques dynamiques.

Pour la partie vocale, le projet utilise Supertonic localement afin de convertir les reponses generees en fichiers audio WAV. Ces fichiers peuvent ensuite etre joues dans un appel de test Twilio. Une extension conversationnelle permet aussi d'utiliser Twilio Gather pour transcrire la voix de l'utilisateur, envoyer le texte a Grok, generer une reponse courte, puis rejouer une reponse audio. Le mode reste tour par tour, et non en audio temps reel. Une extension supplementaire permet de recevoir un callback de statut lorsque l'appel se termine. Si l'appel se termine tres rapidement, le systeme peut envoyer un seul SMS humoristique de suivi. Cette fonctionnalite est limitee a un numero de test verifie, possede une limite stricte, et ne cree pas de boucle d'envoi.

## 12. Conclusion

Le projet demontre un POC fonctionnel de chatbot conversationnel. L'utilisateur peut envoyer un message par SMS, Twilio transmet la demande a Amazon Lex, Lex appelle AWS Lambda, Lambda cherche la reponse dans un fichier CSV, puis Twilio retourne la reponse a l'utilisateur.

Le POC respecte l'objectif principal du laboratoire : comprendre l'integration entre un canal utilisateur, Amazon Lex, AWS Lambda et une source de donnees simple.
