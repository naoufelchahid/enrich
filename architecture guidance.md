# 1- Architecture globale
cette fonctionalite sera integrer par l'ajout d'une twenty app pour entrer les donnes relative a l'envoi, date de debut date de fin , cadence d'envoi, jours etc.. une fois les donner enter et valider ca lance un graph zeroshot avec des node de code et d'agent 
# 2- Orchestration Zeroshot
le graph sera executer par contact seul, por chaque contact resrver il va lancer un graph les contact seront organiser en queue scheduler en fonction du budjet dispo pour achaque contact au moment schdueler il lance le graph le graph sera comme suit: extraction de contact de twenty avec la bonne preselection ==> scheduler ==> agent rechercheur et en parallele agent buyer pesonae==> Agent commercial decideur commercial ==> agent writer ==> agent reviwer (renvoi au writer en cas de refus ==> agent sender )
# 3- Responsabilités
ce qui sera programatique: la selction de contact de twenty et le systeme de queue et la verification prgramatique du mail existance d'un objet du corps etc (inspire toi des test suivant:https://github.com/ethanplusai/sellbird/tree/main/tests), je reste ouvert si il ya une necessite de programatiser une etape mais uniquement si vraimenet necessaire 
le reste des noeud sera des agent mais dote de tools comme script devvelopper au preallable pour les opration d'ecriture et de lecture sur twenty moyenant les api twenty qui seront bien precise dans le prompt et des mcp server pour les operations et des skills on definira cela pour chaque agent 
# 4-Architecture des agents
## agent chercheur 
### role :
il aura les instruction claire de recherche et doit les suivrent strictement en utilsiant tinyfish mecp server pour les recherche et respecter les limites gratuites il utilisera uniquement les outils fetch et search et espacer les requete de 5 secondes 
une fois trouvez des information du site de l'entreprise very sur twenty et met ajour le informations provenent du site officielle prime il modifie uniquemnt les donne compani pas ceux du contact 
### tools :
mcp tinyfish 
script python pour lire et mettre a jour les donnes dans twenty
### system prompt : la methodologie de recherche complete bien detailler 
### skills: comment proceder efficacement a la construction des termes de recherche pour avoir des reusltat pertinent avec tinyfish (a construire en se basant sur les skills de rechrche ) 

## Agent buyer personae
### role 
il recoit des donnes structure du contact (twenty) et analyse le contact a travers un recherche linkedin il sera dote du mcp linkedin extraire les donnes de son linked valider si son poste actuelle et confirme si il est toujours dans l'entreprise depuis son linkedin et determiner son buyer personae en se basant sur le skill buyer personae et lui envoyer un invitation linked in quand c'est toujours permis par linkedin 
### tools:
mcp linkedin 
#### skills :
buyer persona (a consruire en se basant sur guia-matthieuclawfu-skillssur github ) et l'adapter a notre cas d'usage 

## agent comemrcial decideur 
### role 
recois les resultats de recherche de agent chercher et Agent buyer personae et analyse l'entreprise et le buyer persona et la croise avec nos angle commercial pour determiner l'angle commercial et la cas d'usage si le buyer persona n/est pas defini il part uniquement sur les donnes entreprise il doit fournir l'angle et le cas d'usage si pertinent et une recommandation pour la redaction 
### tools:
script de notation 
### system prompt 
decide en fonctions des trois paraamatre suivant la societe son activite le buyer personae et le contexte de l'offre du consultant
### contexte:
un document specifiant les 4 angles commercial avec leurs cas d'usage choisi au volets (docuemts detailler a produire en md)
### skills
j'ai pas d'idee propose un sustee de notation simple avec son script de calcul et orientation vers un angle on fonction du score

## agent writer 
### role 
ecrire l'email en fonction des donnes fourni par le decideur redige un mail dans les regles de l'art en suivant les donnes recus en respectant les directions  
### system prompt 
s'inspirer des suivant pour rediger un system prompt adapter pour notre cas d'usage :
https://github.com/ethanplusai/sellbird/blob/main/prompts/writer.md
https://github.com/ethanplusai/sellbird/blob/main/prompts/system.md
### skills
on fera un bon skill adapter a notre cas en s'inspirant des suivant:
https://github.com/ethanplusai/sellbird/blob/main/skills/email_frameworks.md
https://github.com/rediumvex/hormozi-sales-cold-outreach-claude/blob/main/cold-outreach-board/SKILL.md
et le skills $ humanizer pour humaniser le texte 

## agent reviewer
revise les email ecrit selon les critere de validation donne en contexte et renvoi un verdict rejected with cause and accepted les rejeter seron renvoyer vers le writer 
#### system prompt 
a creer j;ai pas trop d'idees 
### skills
A creer j'ai pas trop d'idees 

## agent sender 
recois le corp de l'email et l-objet et l'adresse verifie si un mail n'a pas ete deja envoyer a cette adresse via thunderbird mcp et envoir apres l'envoi il inscrit dans le contact l'etat de l'envoi sur twenty
## tools
thunder bird mcp 
script for twenty 
# prompt system
procedure calire de l'envoi a ne pas divier par rapport a elle 

5- j'ai pas trop d'idees chalenge moi 

6- j;ai pas trop d'idee chalenge moi 

7- ne faire d\etape deterministe que quand c'est necessaire je prefere que le ssysteme soit plus agentic pour la flexibilite si on met trop de code deterministe peu de contact arriveront jusqu;au bout de la chaine 

8-pour les interuption d'agent reprendre sur le meme thread pour le code reprendre de puis le noeud en ecrasant les donnnes du run interompu 

9- l'evaluation et observabiltes des agent par deep eval et code par pytest 

10 - oui ca doit etre extensible on prevoit de faire un system de suivi des reponse dans un autre graph independant de celui la 