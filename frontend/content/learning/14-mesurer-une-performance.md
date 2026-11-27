## L'essentiel en une phrase

Une bonne performance ne se résume pas à un pourcentage de gain : il faut la comparer à une **référence**, tenir compte du **risque pris** et se méfier des résultats « trop beaux » obtenus sur le passé.

## Les mesures principales

| Mesure | Question à laquelle elle répond |
|---|---|
| Rendement total | Combien ai-je gagné ou perdu ? |
| Rendement annualisé (CAGR) | Quel rendement moyen par an ? |
| Drawdown maximal | Quelle a été la pire chute depuis un sommet ? |
| Volatilité | Le parcours a-t-il été agité ? |
| Ratio de Sharpe | Combien de rendement par unité de risque ? (plus il est élevé, mieux c'est) |
| Comparaison à un indice | Ai-je fait mieux que simplement acheter le marché (ex. S&P 500) ? |

## Exemple (chiffres fictifs)

Votre stratégie a gagné +12 % sur un an. Le S&P 500 a gagné +15 % sur la même période, avec moins de variations. Votre stratégie a donc fait **moins bien** qu'un simple ETF, malgré un gain.

## Les pièges des tests sur le passé (backtests)

- **Biais d'anticipation** (*look-ahead bias*) : utiliser sans le vouloir une information qu'on n'aurait pas eue à l'époque. Le backtesting de Finny l'évite : le signal est calculé à la clôture, l'opération est exécutée à l'ouverture du lendemain.
- **Biais du survivant** : tester seulement les entreprises qui existent encore aujourd'hui oublie celles qui ont disparu, ce qui embellit les résultats.
- **Surapprentissage** (*overfitting*) : ajuster les paramètres jusqu'à obtenir un résultat parfait sur le passé ; la stratégie colle au hasard de cette période et échoue ensuite.
- **Coûts oubliés** : frais, spread, slippage et impôts réduisent fortement les résultats des stratégies qui font beaucoup d'opérations.

## Une règle simple

Un résultat de backtest est une **hypothèse à vérifier**, pas une promesse. S'il ne fonctionne qu'avec des paramètres très précis, il est probablement fragile.

## Les mots à retenir

- **CAGR**, **drawdown**, **ratio de Sharpe**, **indice de référence**, **biais d'anticipation**, **biais du survivant**, **surapprentissage**.

## Les pièges à éviter

- Ne regarder que le rendement.
- Comparer sa performance à une période ou à un indice choisis après coup.
- Croire qu'un bon backtest garantit l'avenir.

## Pratiquer avec Finny

Le **Virtual Portfolio** compare votre portefeuille virtuel au S&P 500 depuis le même point de départ (base 100). Dans **Historical Backtesting**, le tableau affiche CAGR, drawdown, volatilité et Sharpe pour la stratégie **et** pour SPY.
