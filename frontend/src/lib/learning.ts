/**
 * Parcours de cours « Financial Learning » (doc 3 §F) : du niveau débutant au niveau avancé.
 * Le texte de chaque chapitre est dans frontend/content/learning/<fichier>.md (facile à relire et modifier).
 * Contenu pédagogique général : aucun cours de bourse ni chiffre de marché réel (les exemples sont fictifs).
 */

export type Level = "debutant" | "intermediaire" | "avance";

export type QuizQuestion = { q: string; choices: string[]; answer: number; why: string };

export type Lesson = {
  slug: string;
  file: string;
  level: Level;
  title: string;
  minutes: number;
  summary: string;
  quiz: QuizQuestion[];
  ask: string[]; // questions suggérées à l'assistant Finny
};

export const LEVELS: { id: Level; label: string; description: string }[] = [
  { id: "debutant", label: "Débutant", description: "Comprendre la bourse, les actions, les ETF, les obligations et les ordres." },
  { id: "intermediaire", label: "Intermédiaire", description: "Rendement et risque, économie, analyse fondamentale, actualité, stratégies." },
  { id: "avance", label: "Avancé", description: "Analyse technique, gestion des risques, mesure de performance, psychologie." },
];

export const LESSONS: Lesson[] = [
  {
    slug: "la-bourse",
    file: "01-la-bourse.md",
    level: "debutant",
    title: "La bourse, comment ça marche",
    minutes: 6,
    summary: "Le marché où s'échangent les titres, ses acteurs, ses horaires, et pourquoi les cours bougent.",
    quiz: [
      {
        q: "Quand vous achetez une action Apple en bourse, à qui l'achetez-vous en général ?",
        choices: ["À Apple directement", "À un autre investisseur", "À la banque centrale"],
        answer: 1,
        why: "Au quotidien, la bourse est un marché secondaire : les investisseurs s'échangent des titres déjà émis.",
      },
      {
        q: "Qui fixe le prix d'une action ?",
        choices: ["Le régulateur", "L'entreprise chaque matin", "La rencontre entre acheteurs et vendeurs"],
        answer: 2,
        why: "Le cours résulte des échanges : il monte quand les acheteurs sont plus pressés que les vendeurs, et inversement.",
      },
      {
        q: "Hors des heures d'ouverture, quel cours voit-on ?",
        choices: ["Un cours en temps réel", "Le dernier cours de clôture", "Une estimation de Finny"],
        answer: 1,
        why: "Marché fermé, le dernier prix connu est celui de la clôture. Finny ne remplace jamais une donnée manquante par une estimation.",
      },
    ],
    ask: ["C'est quoi la différence entre marché primaire et secondaire ?", "Pourquoi les cours bougent-ils tout le temps ?"],
  },
  {
    slug: "les-actions",
    file: "02-les-actions.md",
    level: "debutant",
    title: "Les actions",
    minutes: 6,
    summary: "Une part de propriété d'une entreprise : droits, risques, capitalisation et causes des variations.",
    quiz: [
      {
        q: "Une entreprise a 2 millions d'actions cotées à 30 $. Quelle est sa capitalisation ?",
        choices: ["30 millions $", "60 millions $", "2 millions $"],
        answer: 1,
        why: "Capitalisation = cours × nombre d'actions = 30 × 2 000 000 = 60 millions $.",
      },
      {
        q: "Quelle est la perte maximale sur une action achetée 100 $ (sans emprunt) ?",
        choices: ["100 $", "Elle est illimitée", "50 $"],
        answer: 0,
        why: "Sans effet de levier, on ne peut pas perdre plus que la somme investie : l'action peut au pire valoir zéro.",
      },
      {
        q: "Une action à 5 $ est-elle forcément moins chère qu'une action à 500 $ ?",
        choices: ["Oui, toujours", "Non : ce qui compte est le prix par rapport aux bénéfices", "Oui, si l'entreprise est connue"],
        answer: 1,
        why: "Le prix unitaire ne dit rien : il faut le comparer aux bénéfices et aux perspectives de l'entreprise.",
      },
    ],
    ask: ["C'est quoi une action, simplement ?", "Pourquoi le prix d'une action baisse après de bons résultats ?"],
  },
  {
    slug: "indices-et-etf",
    file: "03-indices-et-etf.md",
    level: "debutant",
    title: "Les indices et les ETF",
    minutes: 6,
    summary: "S&P 500, Nasdaq-100, Dow Jones : ce qu'ils mesurent, et comment un ETF permet de les acheter en une fois.",
    quiz: [
      {
        q: "Que fait un ETF comme SPY ?",
        choices: ["Il réplique un indice (le S&P 500)", "Il garantit le capital", "Il choisit les meilleures actions chaque jour"],
        answer: 0,
        why: "Un ETF d'indice suit la composition de l'indice. Il monte et baisse avec lui : il ne garantit rien.",
      },
      {
        q: "Pourquoi Finny affiche-t-il « S&P 500 via l'ETF SPY » ?",
        choices: ["Parce que c'est plus joli", "Parce que l'indice lui-même n'est pas accessible avec le plan gratuit", "Parce que SPY est plus précis que l'indice"],
        answer: 1,
        why: "Les indices ne sont pas inclus dans le plan gratuit : Finny suit l'ETF qui les réplique et le dit clairement.",
      },
      {
        q: "Un titre qui pèse 1 % d'un ETF chute de 30 %. Effet approximatif sur l'ETF ?",
        choices: ["−30 %", "−3 %", "−0,3 %"],
        answer: 2,
        why: "1 % × 30 % = 0,3 % : c'est l'intérêt de la diversification.",
      },
    ],
    ask: ["Quelle différence entre une action et un ETF ?", "Pourquoi le Nasdaq-100 contient beaucoup de technologie ?"],
  },
  {
    slug: "les-obligations",
    file: "04-les-obligations.md",
    level: "debutant",
    title: "Les obligations",
    minutes: 6,
    summary: "Prêter à un État ou une entreprise : coupon, échéance, rendement, et le lien entre taux et prix.",
    quiz: [
      {
        q: "Les taux d'intérêt du marché montent. Que devient le prix des obligations déjà émises ?",
        choices: ["Il monte", "Il baisse", "Il ne change pas"],
        answer: 1,
        why: "Les nouvelles obligations rapportent plus : les anciennes doivent baisser de prix pour rester attractives.",
      },
      {
        q: "Qu'est-ce que le coupon ?",
        choices: ["Le prix d'achat", "L'intérêt versé par l'émetteur", "La date de remboursement"],
        answer: 1,
        why: "Le coupon est l'intérêt payé régulièrement, exprimé en pourcentage de la valeur nominale.",
      },
      {
        q: "Pourquoi une entreprise fragile propose-t-elle un coupon plus élevé ?",
        choices: ["Pour rémunérer un risque de non-remboursement plus grand", "Par générosité", "Parce que c'est obligatoire"],
        answer: 0,
        why: "Un coupon élevé compense souvent un risque de crédit plus important.",
      },
    ],
    ask: ["Comment fonctionnent les obligations et les taux d'intérêt ?", "C'est quoi la différence entre taux à 2 ans et à 10 ans ?"],
  },
  {
    slug: "les-dividendes",
    file: "05-les-dividendes.md",
    level: "debutant",
    title: "Les dividendes",
    minutes: 5,
    summary: "La part des bénéfices versée aux actionnaires : dates clés, rendement, et pourquoi elle n'est jamais garantie.",
    quiz: [
      {
        q: "Une action à 80 $ verse 2 $ de dividende par an. Quel est son rendement du dividende ?",
        choices: ["2 %", "2,5 %", "4 %"],
        answer: 1,
        why: "2 ÷ 80 = 0,025, soit 2,5 %.",
      },
      {
        q: "Que se passe-t-il en général le jour du détachement du dividende ?",
        choices: ["Le cours baisse d'environ le montant du dividende", "Le cours double", "La bourse ferme"],
        answer: 0,
        why: "La valeur du dividende sort de l'entreprise : le cours s'ajuste à la baisse d'environ ce montant.",
      },
      {
        q: "Un rendement du dividende très élevé est…",
        choices: ["Toujours une bonne affaire", "Parfois le signe que le marché craint une baisse du dividende", "Garanti pendant 10 ans"],
        answer: 1,
        why: "Si le cours a beaucoup baissé, le rendement affiché grimpe : c'est parfois un signal d'alerte.",
      },
    ],
    ask: ["C'est quoi un dividende ?", "Quelle différence entre rendement du dividende et performance totale ?"],
  },
  {
    slug: "coter-et-passer-un-ordre",
    file: "06-coter-et-passer-un-ordre.md",
    level: "debutant",
    title: "Lire une cotation et passer un ordre",
    minutes: 7,
    summary: "Bid, ask, spread, et les ordres au marché, limite, stop loss et take profit, avec leurs coûts.",
    quiz: [
      {
        q: "Vous voulez acheter au plus à 95 $ alors que l'action vaut 100 $. Quel ordre utiliser ?",
        choices: ["Un ordre au marché", "Un ordre à cours limité à 95 $", "Un take profit"],
        answer: 1,
        why: "L'ordre limite n'est exécuté qu'à 95 $ ou moins. Il peut ne jamais l'être si le prix n'y arrive pas.",
      },
      {
        q: "Qu'est-ce que le spread ?",
        choices: ["L'écart entre prix acheteur et prix vendeur", "Les frais du régulateur", "La variation du jour"],
        answer: 0,
        why: "Le spread est un coût caché : on achète au prix vendeur et on revend au prix acheteur.",
      },
      {
        q: "Un stop loss à 90 $ garantit-il une vente à 90 $ ?",
        choices: ["Oui, toujours", "Non : en cas de chute brutale, la vente peut se faire plus bas", "Oui, sauf le week-end"],
        answer: 1,
        why: "Une fois déclenché, le stop s'exécute au marché : le prix obtenu peut être inférieur au seuil.",
      },
    ],
    ask: ["Quelle différence entre un ordre au marché et un ordre limite ?", "C'est quoi le slippage ?"],
  },
  {
    slug: "rendement-et-risque",
    file: "07-rendement-et-risque.md",
    level: "intermediaire",
    title: "Rendement et risque",
    minutes: 7,
    summary: "Volatilité, drawdown, diversification et horizon : pourquoi protéger son capital est prioritaire.",
    quiz: [
      {
        q: "Après une perte de 50 %, quel gain faut-il pour revenir au point de départ ?",
        choices: ["+50 %", "+75 %", "+100 %"],
        answer: 2,
        why: "100 $ → 50 $ après −50 %. Pour revenir à 100 $, il faut doubler : +100 %.",
      },
      {
        q: "La diversification supprime-t-elle tout risque ?",
        choices: ["Oui", "Non : elle réduit le risque propre à chaque entreprise, pas le risque de marché", "Oui, si on a plus de 10 actions"],
        answer: 1,
        why: "Quand tout le marché baisse, un portefeuille diversifié baisse aussi, mais il évite qu'une seule entreprise le ruine.",
      },
      {
        q: "Que mesure le drawdown maximal ?",
        choices: ["Le meilleur jour", "La pire chute depuis un sommet", "Le nombre d'opérations"],
        answer: 1,
        why: "C'est la baisse la plus forte qu'on aurait subie en achetant au pire moment pendant la période.",
      },
    ],
    ask: ["Comment gérer le risque quand on débute ?", "What is diversification and why does it matter?"],
  },
  {
    slug: "indicateurs-economiques",
    file: "08-indicateurs-economiques.md",
    level: "intermediaire",
    title: "Les indicateurs économiques",
    minutes: 7,
    summary: "Inflation, taux, chômage, PIB, courbe des taux : les lire avec leurs dates et leurs limites.",
    quiz: [
      {
        q: "Pourquoi un chiffre « bon » peut-il faire baisser les marchés ?",
        choices: ["Parce qu'il est moins bon que prévu", "Parce que les marchés n'aiment jamais les bonnes nouvelles", "C'est impossible"],
        answer: 0,
        why: "Les prix intègrent déjà les attentes : c'est l'écart avec ces attentes qui fait bouger les cours.",
      },
      {
        q: "Une courbe des taux inversée signifie que…",
        choices: ["le taux à 2 ans dépasse le taux à 10 ans", "les taux sont négatifs", "la bourse est fermée"],
        answer: 0,
        why: "Normalement, prêter plus longtemps rapporte plus. L'inversion a souvent précédé des ralentissements, sans être systématique.",
      },
      {
        q: "Un indicateur publié aujourd'hui décrit en général…",
        choices: ["la situation de demain", "une période passée (le mois ou le trimestre précédent)", "la situation en temps réel"],
        answer: 1,
        why: "Les statistiques sont publiées avec retard : Finny affiche toujours leur date d'observation.",
      },
    ],
    ask: ["Quels indicateurs économiques surveiller en ce moment et pourquoi ?", "Pourquoi l'inflation influence les taux d'intérêt ?"],
  },
  {
    slug: "analyse-fondamentale",
    file: "09-analyse-fondamentale.md",
    level: "intermediaire",
    title: "L'analyse fondamentale",
    minutes: 8,
    summary: "Chiffre d'affaires, bénéfice, BPA, PER, marges et dette : juger si le prix d'une entreprise paraît raisonnable.",
    quiz: [
      {
        q: "Une action vaut 120 $ et le bénéfice par action est de 6 $. Quel est le PER ?",
        choices: ["6", "20", "126"],
        answer: 1,
        why: "PER = cours ÷ BPA = 120 ÷ 6 = 20.",
      },
      {
        q: "Un BPA « estimé » dans un calendrier de résultats est…",
        choices: ["un résultat publié", "une prévision d'analystes", "une donnée garantie"],
        answer: 1,
        why: "Les estimations sont des prévisions : le chiffre réel n'est connu qu'à la publication.",
      },
      {
        q: "Comment comparer correctement des PER ?",
        choices: ["Entre entreprises d'un même secteur et dans le temps", "Avec n'importe quelle entreprise", "On ne peut jamais comparer"],
        answer: 0,
        why: "Les niveaux de PER habituels varient beaucoup d'un secteur à l'autre.",
      },
    ],
    ask: ["Explique-moi l'analyse fondamentale simplement.", "C'est quoi le PER et comment l'utiliser ?"],
  },
  {
    slug: "lire-l-actualite",
    file: "10-lire-l-actualite.md",
    level: "intermediaire",
    title: "Lire l'actualité financière avec recul",
    minutes: 6,
    summary: "Séparer faits, interprétations, hypothèses et prévisions, et se méfier des explications après coup.",
    quiz: [
      {
        q: "« Le titre devrait monter de 20 % d'ici l'été. » C'est…",
        choices: ["un fait", "une prévision", "une donnée officielle"],
        answer: 1,
        why: "C'est une prévision : la catégorie la plus incertaine.",
      },
      {
        q: "Un titre baisse le jour d'une actualité. Peut-on dire que l'actualité a causé la baisse ?",
        choices: ["Oui, toujours", "C'est une cause possible, pas prouvée", "Non, jamais"],
        answer: 1,
        why: "D'autres causes peuvent jouer (marché entier en baisse, attentes déjà intégrées…).",
      },
      {
        q: "Quel est le premier réflexe face à une actualité alarmiste ?",
        choices: ["Vendre immédiatement", "Vérifier la source, la date et le fait précis", "La partager"],
        answer: 1,
        why: "Qui parle, quand, et quel fait vérifiable : avant toute décision.",
      },
    ],
    ask: ["Y a-t-il des mouvements inhabituels sur les marchés ? Quelles causes possibles ?", "Comment distinguer un fait d'une opinion dans un article financier ?"],
  },
  {
    slug: "strategies-de-base",
    file: "11-strategies-de-base.md",
    level: "intermediaire",
    title: "Les stratégies d'investissement de base",
    minutes: 7,
    summary: "Acheter et conserver, investissement programmé (DCA), rééquilibrage : des règles simples et disciplinées.",
    quiz: [
      {
        q: "Qu'est-ce que l'investissement programmé (DCA) ?",
        choices: ["Investir le même montant à intervalles réguliers", "Tout investir le jour le plus bas", "Changer d'actions chaque semaine"],
        answer: 0,
        why: "Le DCA lisse le prix d'achat : on achète plus de parts quand c'est moins cher.",
      },
      {
        q: "À quoi sert le rééquilibrage ?",
        choices: ["À revenir à la répartition choisie", "À doubler les gains", "À éviter toute baisse"],
        answer: 0,
        why: "Il ramène le portefeuille à la répartition voulue et contrôle ainsi le risque.",
      },
      {
        q: "Pourquoi écrire ses règles à l'avance ?",
        choices: ["Pour ne pas les changer sous le coup de l'émotion", "Parce que c'est obligatoire", "Pour payer moins de frais"],
        answer: 0,
        why: "Les décisions prises à froid sont plus fiables que celles prises pendant une forte hausse ou une panique.",
      },
    ],
    ask: ["Quelle stratégie simple pour un débutant avec un petit budget ?", "Avantages et limites de l'investissement programmé ?"],
  },
  {
    slug: "analyse-technique",
    file: "12-analyse-technique.md",
    level: "avance",
    title: "L'analyse technique",
    minutes: 8,
    summary: "Tendances, supports, résistances, volumes et moyennes mobiles : ce qu'ils montrent et leurs limites.",
    quiz: [
      {
        q: "Qu'est-ce qu'une moyenne mobile sur 50 jours ?",
        choices: ["La moyenne des 50 dernières clôtures, recalculée chaque jour", "Le prix prévu dans 50 jours", "Le volume moyen"],
        answer: 0,
        why: "Elle lisse les variations pour montrer la tendance, avec un certain retard.",
      },
      {
        q: "Principal défaut des signaux de croisement de moyennes mobiles ?",
        choices: ["Ils arrivent en retard et donnent de faux signaux sans tendance", "Ils sont illégaux", "Ils ne fonctionnent que le lundi"],
        answer: 0,
        why: "Les moyennes suivent le prix : dans un marché sans direction, elles se croisent souvent pour rien.",
      },
      {
        q: "Un support est…",
        choices: ["une zone où le prix a souvent cessé de baisser", "un prix garanti", "le plus haut historique"],
        answer: 0,
        why: "C'est une zone où des acheteurs sont souvent apparus. Rien ne garantit qu'elle tiendra encore.",
      },
    ],
    ask: ["Explique-moi l'analyse technique et ses limites.", "C'est quoi un support et une résistance ?"],
  },
  {
    slug: "gestion-des-risques",
    file: "13-gestion-des-risques.md",
    level: "avance",
    title: "La gestion des risques",
    minutes: 8,
    summary: "Taille de position, stop loss, ratio risque/rendement, corrélation : décider à l'avance combien on accepte de perdre.",
    quiz: [
      {
        q: "Capital 2 000 $, risque maximal 1 % par idée, stop à 4 $ sous le prix d'achat. Combien d'actions au maximum ?",
        choices: ["5", "20", "50"],
        answer: 0,
        why: "1 % de 2 000 $ = 20 $ de risque ; 20 $ ÷ 4 $ par action = 5 actions.",
      },
      {
        q: "Dix entreprises du même secteur forment-elles un portefeuille bien diversifié ?",
        choices: ["Oui", "Non : elles sont souvent fortement corrélées", "Oui, si elles sont grandes"],
        answer: 1,
        why: "Des titres corrélés montent et baissent ensemble : c'est presque une seule position.",
      },
      {
        q: "Que faut-il éviter après une perte ?",
        choices: ["Analyser son erreur", "Augmenter sa mise pour se « refaire »", "Revoir son plan"],
        answer: 1,
        why: "Augmenter la mise sous l'effet de l'émotion est l'une des erreurs les plus coûteuses.",
      },
    ],
    ask: ["Comment calculer la taille d'une position ?", "C'est quoi le ratio risque/rendement ?"],
  },
  {
    slug: "mesurer-une-performance",
    file: "14-mesurer-une-performance.md",
    level: "avance",
    title: "Mesurer une performance (et éviter les pièges)",
    minutes: 8,
    summary: "CAGR, drawdown, Sharpe, comparaison à un indice, et les biais des tests sur le passé.",
    quiz: [
      {
        q: "Votre stratégie gagne +12 % quand le S&P 500 gagne +15 %. Elle a…",
        choices: ["battu le marché", "fait moins bien qu'un simple ETF", "fait exactement comme le marché"],
        answer: 1,
        why: "Un gain ne suffit pas : il faut le comparer à une référence sur la même période.",
      },
      {
        q: "Qu'est-ce que le biais d'anticipation dans un backtest ?",
        choices: ["Utiliser une information qu'on n'aurait pas eue à l'époque", "Oublier les frais", "Tester trop peu d'actions"],
        answer: 0,
        why: "Par exemple décider avec le cours de clôture et acheter à ce même cours. Finny exécute le lendemain à l'ouverture.",
      },
      {
        q: "Une stratégie parfaite sur le passé avec des paramètres très précis est probablement…",
        choices: ["fiable", "surajustée au hasard de cette période", "garantie"],
        answer: 1,
        why: "C'est le surapprentissage : elle colle au passé et risque d'échouer ensuite.",
      },
    ],
    ask: ["C'est quoi le ratio de Sharpe ?", "Pourquoi un bon backtest ne garantit pas l'avenir ?"],
  },
  {
    slug: "psychologie-de-l-investisseur",
    file: "15-psychologie-de-l-investisseur.md",
    level: "avance",
    title: "La psychologie de l'investisseur",
    minutes: 6,
    summary: "Aversion à la perte, FOMO, excès de confiance, ancrage : reconnaître ses biais et s'en protéger.",
    quiz: [
      {
        q: "Vous attendez qu'une action « revienne à votre prix d'achat » pour la vendre. C'est…",
        choices: ["l'ancrage", "la diversification", "le rééquilibrage"],
        answer: 0,
        why: "Le prix d'achat n'a aucune importance pour le marché ; la bonne question : l'achèteriez-vous aujourd'hui à ce prix ?",
      },
      {
        q: "Acheter après une forte hausse parce que « tout le monde gagne » relève de…",
        choices: ["la FOMO (peur de rater)", "l'analyse fondamentale", "la gestion des risques"],
        answer: 0,
        why: "La peur de rater pousse à acheter tard, souvent au plus haut.",
      },
      {
        q: "Meilleure protection contre ses propres biais ?",
        choices: ["Suivre les réseaux sociaux", "Un plan écrit à l'avance et un journal de décisions", "Regarder ses positions toutes les heures"],
        answer: 1,
        why: "Des règles décidées à froid et un journal honnête limitent les décisions émotionnelles.",
      },
    ],
    ask: ["Quels sont les biais les plus dangereux pour un débutant ?", "Comment rester calme quand le marché baisse ?"],
  },
];

export function getLesson(slug: string): Lesson | undefined {
  return LESSONS.find((l) => l.slug === slug);
}

export function neighbours(slug: string): { prev?: Lesson; next?: Lesson } {
  const i = LESSONS.findIndex((l) => l.slug === slug);
  return { prev: i > 0 ? LESSONS[i - 1] : undefined, next: i >= 0 && i < LESSONS.length - 1 ? LESSONS[i + 1] : undefined };
}
