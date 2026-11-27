## L'essentiel en une phrase

Pour acheter ou vendre en bourse, on passe un **ordre** à un courtier ; le type d'ordre choisi (au marché, à cours limité, stop…) décide **quand** et **à quel prix** il peut être exécuté.

## Lire une cotation

| Élément | Signification |
|---|---|
| Cours | Dernier prix échangé |
| Variation | Écart avec la clôture de la veille, en $ et en % |
| Prix acheteur (*bid*) | Le meilleur prix qu'un acheteur propose |
| Prix vendeur (*ask*) | Le meilleur prix qu'un vendeur demande |
| Écart (*spread*) | Différence entre les deux : c'est un coût caché |
| Volume | Nombre de titres échangés |

## Les principaux types d'ordres

- **Ordre au marché** : exécuté tout de suite au meilleur prix disponible. Avantage : rapide. Inconvénient : le prix final peut être un peu moins bon que prévu (c'est le **slippage**).
- **Ordre à cours limité** : vous fixez un prix maximum (achat) ou minimum (vente). Il n'est exécuté que si le marché atteint ce prix — sinon il reste en attente.
- **Stop loss** : ordre de vente déclenché si le cours **descend** sous un seuil, pour limiter une perte. Attention : une fois déclenché, il s'exécute au marché, parfois **sous** le seuil si le cours chute brutalement.
- **Take profit** : vente déclenchée quand le cours **monte** jusqu'à un objectif.

## Les coûts d'un ordre

1. Les **frais** du courtier.
2. Le **spread** (écart acheteur/vendeur).
3. Le **slippage** sur les ordres au marché.

## Exemple (chiffres fictifs)

Cours : 100 $, acheteurs à 99,95 $, vendeurs à 100,05 $. Un ordre d'achat au marché paie environ 100,05 $. Un ordre limite à 99 $ attendra que des vendeurs acceptent 99 $… ce qui peut ne jamais arriver.

## Les mots à retenir

- **Bid / ask / spread**, **ordre au marché**, **ordre limite**, **stop loss**, **take profit**, **slippage**.

## Les pièges à éviter

- Passer un ordre au marché sur un titre peu échangé : le spread peut être large.
- Placer un stop loss trop proche du cours : les variations normales le déclenchent.
- Oublier qu'un ordre limite peut ne jamais être exécuté.

## Pratiquer avec Finny

Dans **Investment Simulator**, passez un ordre limite sous le cours actuel : il reste « En attente » tant que le prix observé ne remplit pas la condition. Les hypothèses de coûts (frais 0,1 %, spread 0,05 %, slippage 0,05 %) sont affichées sous le formulaire.
