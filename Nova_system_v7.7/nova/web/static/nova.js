(() => {
  'use strict';

  const tg = window.Telegram?.WebApp;
  const state = {
    initData: tg?.initData || 'preview-session',
    user: null,
    wallet: null,
    rarities: [],
    settings: {},
    page: 'home',
    history: [],
    lang: localStorage.getItem('nova-lang') || 'en',
    marketplaceAllowedRarities: [],
    auctionAllowedRarities: [],
    market: {page: 0, hasMore: true, loading: false, query: '', rarity: '', sort: 'newest'},
    auction: {page: 0, hasMore: true, loading: false, query: '', rarity: '', sort: 'newest'},
    showcase: {rarity: null, cards: [], index: 0, timer: null},
    walletAddressRevealed: false,
    daily: null,
    countdownTimer: null,
    observer: null,
    selectedHaremCard: null,
    dailyClaimKey: null,
    lootboxInfo: null,
    lootboxKey: null,
    lootboxOpening: false,
    lootboxPrizes: [],
    lootboxBoxes: [],
    lootboxExpanded: false,
    lootboxBoxId: null,
    club: null,
    clubPlans: [],
    clubSelectedDays: null,
    ownerSectionModal: null,
    ownerReturnSection: null,
    ownerUser: null,
    slot: {rules: null, busy: false, key: null},
    mines: {mode: 'bomb', rules: null, game: null, busy: false, startKey: null, startFingerprint: null},
    plinko: {rules: null, risk: 'medium', busy: false, key: null, result: null},
    space3D: null,
    walletChartFx: null,
    explore: {
      engine: null,
      loading: false,
      loaded: false,
      view: 'space',
      hudHidden: false,
      spatialBound: false,
      planetKind: 'wealth',
      planetStats: null,
      novaRange: '1h',
      novaData: null,
      marketData: null,
      marketQuery: '',
      coinSymbol: null,
      coinRange: '1h',
      coinData: null,
      charts: {},
      quality: localStorage.getItem('nova-explore-quality') || 'ultra',
      audioEnabled: localStorage.getItem('nova-explore-audio') === '1',
      trackIndex: Math.max(0, Math.min(2, Number(localStorage.getItem('nova-explore-track') || 0))),
      volume: (() => {
        const raw = Number(localStorage.getItem('nova-explore-volume'));
        return Number.isFinite(raw) ? Math.max(0, Math.min(1, raw)) : 0.65;
      })(),
      musicReactive: localStorage.getItem('nova-explore-reactive') !== '0',
      cameraMode: 'orbit',
      photoMode: false,
      musicDrawerOpen: false,
      tracks: [
        { id: 0, title: 'Event Horizon Organ', subtitle: 'Solemn D-minor cathedral organ' },
        { id: 1, title: 'Orbital Piano', subtitle: 'Intimate felt piano in orbit' },
        { id: 2, title: 'Time Dilation', subtitle: 'Soft 1Hz pulse & glass sky' },
      ],
      coinTipSymbol: null,
    },
  };

  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => Array.from(root.querySelectorAll(s));

  const tr = {
    en: {
      verifying: 'Verifying secure Telegram session',
      welcome: 'WELCOME BACK',
      availableBalance: 'AVAILABLE BALANCE',
      walletSecured: 'Wallet secured',
      featuredRarity: 'FEATURED COLLECTION',
      yourUniverse: 'YOUR UNIVERSE',
      exploreNova: 'Explore Nova',
      wallet: 'Wallet',
      walletSub: 'Balance & transfers',
      marketplace: 'Marketplace',
      marketSub: 'Collect & trade cards',
      dailyReward: 'Daily Reward',
      dailySub: 'Claim your bonus',
      lootBox: 'LootBox',
      lootboxSub: 'Cards & NOVA prizes',
      comingSoon: 'Coming soon',
      airDrops: 'AirDrops',
      airdropSub: 'Redeem a code',
      auctionHouse: 'Auction House',
      auctionSub: 'Bid for rare cards',
      novaClub: 'Nova Club',
      clubSub: 'Member benefits',
      leaderboard: 'Leaderboard',
      leaderSub: 'Top 20 players',
      controlPanel: 'Control Panel',
      ownerTools: 'Owner tools',
      miniGames: 'Mini Games',
      gamesSub: 'Play & earn',
      homeNote: 'A living economy, powered by players.',
      yourAssets: 'YOUR ASSETS',
      totalAssets: 'TOTAL ASSETS',
      availablePlusLocked: 'Available + locked',
      balanceCurve: 'BALANCE TRAJECTORY',
      last10Steps: 'Last 10 settled steps',
      liveCurve: '✦ Live balance curve',
      cardCollection: 'CARD COLLECTION',
      cardsInHarem: 'Cards in your harem',
      playerMarket: 'PLAYER MARKET',
      marketTagline: 'Find your next favourite card',
      marketDescription: 'Browse player listings and make a deal.',
      liveListings: 'LIVE LISTINGS',
      auctionRoom: 'AUCTION ROOM',
      auctionTagline: 'Compete for rare finds',
      auctionDescription: 'Follow the bids and claim the card you want.',
      activeAuctions: 'ACTIVE AUCTIONS',
      auctionShort: 'Auction',
      leaderboardShort: 'Leaderboard',
      games: 'Games',
      colorPalette: 'Color palette',
      choosePalette: 'Choose a colour theme',
      paletteApplied: 'Colour theme updated',
      swipeToConfirm: 'SWIPE TO CONFIRM',
      swipeIrreversible: 'Swipe to confirm this action',
      confirming: 'Confirming securely…',
      back: 'Back',
      totalAvailable: 'AVAILABLE NOVA',
      walletAddress: 'WALLET ADDRESS',
      lockedFunds: 'Locked funds',
      transferNova: 'Transfer NOVA',
      latestActivity: 'LATEST ACTIVITY',
      recentTransactions: 'Recent transactions',
      noTransactions: 'No transactions yet',
      playerExchange: 'PLAYER EXCHANGE',
      searchCards: 'Search name or card ID',
      allRarities: 'All rarities',
      newest: 'Newest',
      oldest: 'Oldest',
      priceLow: 'Price: low to high',
      priceHigh: 'Price: high to low',
      sellCard: 'Sell a card',
      dailyDrop: 'DAILY DROP',
      fortuneAwaits: 'A little fortune awaits',
      rewardUnlocked: 'REWARD CLAIMED',
      claimsRemaining: 'CLAIMS REMAINING',
      rewardRange: 'REWARD RANGE',
      nextWindow: 'Next window in',
      claimReward: 'Claim reward',
      underConstruction: 'UNDER CONSTRUCTION',
      comingCopy: 'This feature is being crafted. Check back soon for something special.',
      communityGifts: 'COMMUNITY GIFTS',
      redeemCode: 'Redeem a gift code',
      redeemCopy: 'Enter a code shared in the official Nova updates channel.',
      redeemNow: 'Redeem now',
      checkNewCodes: 'Check for new gift codes',
      liveBidding: 'LIVE BIDDING',
      bidLow: 'Lowest bid',
      bidHigh: 'Highest bid',
      listForAuction: 'List a card',
      membership: 'EXCLUSIVE MEMBERSHIP',
      clubTagline: '30-day login calendar, Casino Cashback, and private member prestige.',
      membershipFrom: 'Membership from',
      clubCalendarEyebrow: '30-DAY REWARD CALENDAR',
      loginRewardTitle: 'Login Reward',
      clubCalendarHint: 'Days must be claimed sequentially. Cycle restarts smoothly after day 30.',
      choosePlan: 'Select duration',
      subscription: 'Subscription',
      netFee: 'Net fee',
      totalToPay: 'Total',
      clubServerNote: 'All durations stack directly onto active memberships.',
      withdraw: 'Withdraw',
      hallOfPlayers: 'HALL OF PLAYERS',
      topWealth: 'Top wealth',
      dailyVolume: 'Daily volume',
      mostCards: 'Most cards',
      systemOverview: 'SYSTEM OVERVIEW',
      transferSettings: 'Transfer settings',
      home: 'Home',
      loading: 'Loading…',
      buy: 'Buy',
      bid: 'Bid',
      cancel: 'Cancel',
      confirm: 'Confirm',
      close: 'Close',
      save: 'Save',
      success: 'Success',
      failed: 'Failed',
      myListings: 'My listings',
      myAuctions: 'My auctions',
      chooseCard: 'Choose a card',
      noCards: 'No available cards to list',
      active: 'Active',
      expiresIn: 'Expires in',
      seller: 'Seller',
      currentBid: 'Current bid',
      startingPrice: 'Starting price',
      cardId: 'Card ID',
      totalGathers: 'Total gathers',
      rarity: 'Rarity',
      minimum: 'Minimum',
      maximum: 'Maximum',
      fee: 'Commission fee',
      net: 'Your net proceeds',
      enterAddress: 'Wallet address',
      amount: 'Amount (NOVA)',
      comment: 'Comment (optional)',
      continue: 'Continue',
      recipient: 'Recipient',
      totalDebit: 'Total debit',
      available: 'Available',
      locked: 'Locked',
      insufficient: 'Insufficient balance',
      search: 'Search',
      noListings: 'No active listings found',
      noAuctions: 'No active auctions found',
      noResults: 'No results found',
      viewDetails: 'View details',
      createListing: 'Create listing',
      createAuction: 'Create auction',
      price: 'Price',
      basePrice: 'Starting price',
      nextBid: 'Your bid',
      bidLock: 'This amount will be locked until the auction ends or you are outbid.',
      cancelListing: 'Cancel listing',
      cancelAuction: 'Cancel auction',
      noActivity: 'No activity yet',
      topPlayers: 'Top players',
      updated: 'Updated',
      claims: 'Claims',
      reward: 'Reward',
      redeeming: 'Redeeming…',
      processing: 'Processing securely…',
      paymentConfirm: 'Confirm transfer',
      transferReview: 'Review your transfer',
      buyConfirm: 'Confirm purchase',
      bidConfirm: 'Confirm bid',
      listConfirm: 'Confirm listing',
      auctionConfirm: 'Confirm auction',
      dailyWait: 'Reward window complete',
      dailyReady: 'You have a reward ready to claim',
      ownerOnly: 'Owner access only',
      saveSuccess: 'Settings saved',
      cleanupDone: 'Cleanup completed',
      codeCreated: 'Airdrop code created',
      treasuryTransfer: 'Treasury transfer',
      treasuryBurn: 'Burn NOVA',
      copy: 'Copy',
      copied: 'Copied to clipboard',
      loadingMore: 'Loading more cards…',
      noMore: 'You have reached the end.',
      backHome: 'Back to Nova',
      unverified: 'Open this Mini App from the Nova Telegram bot.',
      sessionExpired: 'Your Telegram session expired. Close and reopen the Mini App.',
      marketIntel: 'LIVE MARKET STATS',
      lowestMarket: 'Lowest market',
      avgMarket: 'Market average',
      lowestAuction: 'Lowest auction',
      activeCompeting: 'Active on market',
      tapInspect: 'Tap to inspect & view stats ↗',
      showAddress: 'Show wallet address',
      hideAddress: 'Hide wallet address',
      exploreTab: 'Explore',
      exploreInNova: 'Explore In Nova',
      planetShort: 'Planet',
      universeShort: 'Universe',
      marketHoleShort: 'Market',
      exploreDragHint: 'Drag 360° to look around · Tap a celestial body to enter',
      exploreOrbitalHint: 'Drag scene to orbit 3D view · Scroll/pinch to zoom · Drag card headers',
      downloadingAssets: 'Downloading 3D space pack',
      compilingShaders: 'Compiling PBR & ray shaders',
      returnToSpace: 'Space',
      planetTitle: 'Nova Planet · Live Economy',
      cryptoMarketTitle: 'Live Crypto Market',
      searchCoins: 'Search coin (BTC, ETH, SOL, TON…)',
      allUsdPairs: 'ALL SPOT USD PAIRS',
      allCoins: 'All coins',
      rotateTitle: 'Rotate your device',
      rotateBody: 'Turn your phone to landscape mode to enter the high-detail 3D Nova cockpit.',
      tryRotate: 'Try auto-rotate',
      live: 'Live',
      enter: 'Enter',
      swipeToExplore: 'Swipe to explore',
      welcomeUniverse: 'Welcome to Nova Universe',
      discoverTradeEarn: 'Discover. Trade. Earn.',
      planetCardTitle: 'Nova Planet',
      planetCardSub: 'Top Players · Stats · Achievements',
      universeCardTitle: 'Nova Universe',
      universeCardSub: 'Nova Price · Charts · Analysis',
      marketCardTitle: 'Market',
      marketCardSub: 'Live Crypto Market · Binance',
      qualityUltra: 'Ultra',
      qualityBalanced: 'Balanced',
      qualitySmooth: 'Smooth',
      openChart: 'Open Chart',
      minimize: 'Minimize',
      tourBtn: 'Tour',
      pilotBtn: 'Pilot',
      saveSnap: 'Save PNG',
      exitPhoto: 'Exit Photo',
      musicTitle: 'COSMIC SCORE',
      volumeLabel: 'Volume',
      reactiveGlow: 'Music-reactive ring pulse',
      track0: 'Event Horizon Organ',
      track1: 'Orbital Piano',
      track2: 'Time Dilation',
    },
    fa: {
      verifying: 'در حال بررسی ورود امن تلگرام…',
      welcome: 'خوش برگشتی',
      availableBalance: 'موجودی قابل برداشت',
      walletSecured: 'کیف پولت آماده‌ست',
      featuredRarity: 'کالکشن ویژه',
      yourUniverse: 'همه‌چیز نوا',
      exploreNova: 'بخش‌های نوا',
      wallet: 'کیف پول',
      walletSub: 'موجودی و انتقال وجه',
      marketplace: 'بازار کارت',
      marketSub: 'خرید و فروش کارت‌ها',
      dailyReward: 'جایزه روزانه',
      dailySub: 'جایزه امروزت رو بگیر',
      lootBox: 'لوت‌باکس',
      lootboxSub: 'کارت‌ها و جوایز نوا',
      comingSoon: 'به‌زودی',
      airDrops: 'کدهای هدیه',
      airdropSub: 'کد هدیه‌ات رو وارد کن',
      auctionHouse: 'مزایده‌ها',
      auctionSub: 'برای کارت‌های خاص پیشنهاد بده',
      novaClub: 'باشگاه نوا',
      clubSub: 'امکانات ویژه اعضا',
      leaderboard: 'جدول رتبه‌بندی',
      leaderSub: '۲۰ بازیکن برتر',
      controlPanel: 'پنل مدیریت',
      ownerTools: 'ابزارهای مدیریت',
      miniGames: 'بازی‌ها',
      gamesSub: 'بازی کن و جایزه بگیر',
      homeNote: 'اقتصاد نوا با مشارکت بازیکن‌ها زنده‌ست.',
      yourAssets: 'دارایی‌های تو',
      totalAssets: 'مجموع دارایی',
      availablePlusLocked: 'موجودی آزاد به‌علاوه موجودی قفل‌شده',
      balanceCurve: 'نمودار روند موجودی',
      last10Steps: '۱۰ تراکنش اخیر ثبت‌شده',
      liveCurve: '✦ نمودار زنده موجودی',
      cardCollection: 'مجموعه کارت‌ها',
      cardsInHarem: 'کارت‌های هارم تو',
      playerMarket: 'بازار بازیکن‌ها',
      marketTagline: 'کارت بعدیِ مجموعه‌ات رو پیدا کن',
      marketDescription: 'آگهی‌ها رو ببین و با بقیه بازیکن‌ها معامله کن.',
      liveListings: 'آگهی فعال',
      auctionRoom: 'تالار مزایده',
      auctionTagline: 'برای کارت‌های کمیاب رقابت کن',
      auctionDescription: 'پیشنهادها رو دنبال کن و کارت دلخواهت رو به دست بیار.',
      activeAuctions: 'مزایده فعال',
      auctionShort: 'مزایده',
      leaderboardShort: 'رتبه‌ها',
      games: 'بازی‌ها',
      colorPalette: 'رنگ‌بندی',
      choosePalette: 'تم رنگی دلخواهت رو انتخاب کن',
      paletteApplied: 'تم رنگی تغییر کرد',
      swipeToConfirm: 'برای تأیید بکش',
      swipeIrreversible: 'برای تأیید این کار بکش',
      confirming: 'در حال تأیید…',
      back: 'بازگشت',
      totalAvailable: 'موجودی قابل برداشت',
      walletAddress: 'آدرس کیف پول',
      lockedFunds: 'موجودی قفل‌شده',
      transferNova: 'انتقال نوا',
      latestActivity: 'آخرین فعالیت‌ها',
      recentTransactions: 'تراکنش‌های اخیر',
      noTransactions: 'هنوز تراکنشی ثبت نشده.',
      playerExchange: 'بازار بازیکن‌ها',
      searchCards: 'نام کارت یا شناسه رو جست‌وجو کن',
      allRarities: 'همه سطح‌ها',
      newest: 'جدیدترین',
      oldest: 'قدیمی‌ترین',
      priceLow: 'ارزان‌ترها',
      priceHigh: 'گران‌ترها',
      sellCard: 'فروش کارت',
      dailyDrop: 'جایزه روزانه',
      fortuneAwaits: 'یه جایزه خوب در انتظارت هست',
      rewardUnlocked: 'جایزه دریافت شد',
      claimsRemaining: 'دفعات باقی‌مانده',
      rewardRange: 'محدوده جایزه',
      nextWindow: 'زمان تا نوبت بعدی',
      claimReward: 'دریافت جایزه',
      underConstruction: 'این بخش آماده نیست',
      comingCopy: 'این بخش هنوز آماده نشده؛ به‌زودی با امکانات جدید برمی‌گردیم.',
      communityGifts: 'هدیه‌های نوا',
      redeemCode: 'کد هدیه رو وارد کن',
      redeemCopy: 'کدی رو که در کانال رسمی نوا منتشر شده اینجا وارد کن.',
      redeemNow: 'ثبت و دریافت هدیه',
      checkNewCodes: 'بررسی کدهای جدید در کانال',
      liveBidding: 'مزایده زنده',
      bidLow: 'کمترین پیشنهاد',
      bidHigh: 'بیشترین پیشنهاد',
      listForAuction: 'ثبت کارت در مزایده',
      membership: 'عضویت ویژه',
      clubTagline: 'تقویم ۳۰ روزه جوایز، کش‌بک بازی‌ها و امکانات انحصاری اعضا.',
      membershipFrom: 'شروع عضویت از',
      clubCalendarEyebrow: 'تقویم ۳۰ روزه جوایز',
      loginRewardTitle: 'جایزه روزانه باشگاه',
      clubCalendarHint: 'روزها باید به ترتیب دریافت شوند. بعد از روز ۳۰، دوره از نو آغاز می‌شود.',
      choosePlan: 'انتخاب مدت عضویت',
      subscription: 'هزینه اشتراک',
      netFee: 'کارمزد شبکه',
      totalToPay: 'مبلغ نهایی',
      clubServerNote: 'تمامی پلن‌ها به زمان عضویت فعلی شما اضافه می‌شوند.',
      withdraw: 'برداشت',
      hallOfPlayers: 'بازیکن‌های برتر',
      topWealth: 'بیشترین موجودی',
      dailyVolume: 'بیشترین انتقال امروز',
      mostCards: 'بیشترین تعداد کارت',
      systemOverview: 'وضعیت کلی سیستم',
      transferSettings: 'تنظیمات انتقال',
      home: 'خانه',
      loading: 'در حال بارگذاری…',
      buy: 'خرید',
      bid: 'پیشنهاد قیمت',
      cancel: 'لغو',
      confirm: 'تأیید',
      close: 'بستن',
      save: 'ذخیره',
      success: 'انجام شد',
      failed: 'ناموفق بود',
      myListings: 'آگهی‌های من',
      myAuctions: 'مزایده‌های من',
      chooseCard: 'انتخاب کارت',
      noCards: 'کارت قابل فروشی در هارمت نداری.',
      active: 'فعال',
      expiresIn: 'زمان باقی‌مانده',
      seller: 'فروشنده',
      currentBid: 'آخرین پیشنهاد',
      startingPrice: 'قیمت شروع',
      cardId: 'شناسه کارت',
      totalGathers: 'تعداد کل دریافت‌ها',
      rarity: 'سطح کمیابی',
      minimum: 'حداقل',
      maximum: 'حداکثر',
      fee: 'کارمزد',
      net: 'مبلغی که دریافت می‌کنی',
      enterAddress: 'آدرس کیف پول مقصد',
      amount: 'مبلغ (نوا)',
      comment: 'توضیح (اختیاری)',
      continue: 'ادامه',
      recipient: 'گیرنده',
      totalDebit: 'مبلغ نهایی کسرشده',
      available: 'قابل برداشت',
      locked: 'قفل‌شده',
      insufficient: 'موجودی کافی نیست',
      search: 'جست‌وجو',
      noListings: 'فعلاً آگهی فعالی وجود نداره.',
      noAuctions: 'فعلاً مزایده فعالی وجود نداره.',
      noResults: 'چیزی پیدا نشد.',
      viewDetails: 'جزئیات',
      createListing: 'ثبت آگهی فروش',
      createAuction: 'ساخت مزایده',
      price: 'قیمت',
      basePrice: 'قیمت شروع',
      nextBid: 'مبلغ پیشنهاد تو',
      bidLock: 'این مبلغ تا پایان مزایده یا ثبت پیشنهاد بالاتر، قفل می‌مونه.',
      cancelListing: 'لغو آگهی',
      cancelAuction: 'لغو مزایده',
      noActivity: 'هنوز فعالیتی ثبت نشده.',
      topPlayers: 'بازیکن‌های برتر',
      updated: 'آخرین به‌روزرسانی',
      claims: 'دفعات دریافت',
      reward: 'جایزه',
      redeeming: 'در حال ثبت کد…',
      processing: 'در حال انجام…',
      paymentConfirm: 'تأیید انتقال',
      transferReview: 'بازبینی انتقال',
      buyConfirm: 'تأیید خرید',
      bidConfirm: 'تأیید پیشنهاد',
      listConfirm: 'تأیید آگهی',
      auctionConfirm: 'تأیید مزایده',
      dailyWait: 'سهمیه امروزت تموم شده',
      dailyReady: 'یه جایزه برای دریافت داری',
      ownerOnly: 'این بخش فقط برای مالک در دسترسه',
      saveSuccess: 'تغییرات ذخیره شد',
      cleanupDone: 'پاک‌سازی با موفقیت انجام شد',
      codeCreated: 'کد هدیه ساخته شد',
      treasuryTransfer: 'انتقال از خزانه',
      treasuryBurn: 'حذف نوا از خزانه',
      copy: 'کپی',
      copied: 'کپی شد',
      loadingMore: 'در حال بارگذاری کارت‌های بیشتر…',
      noMore: 'به انتهای فهرست رسیدی.',
      backHome: 'بازگشت به نوا',
      unverified: 'مینی‌اپ رو از داخل ربات تلگرام نوا باز کن.',
      sessionExpired: 'نشست تلگرام منقضی شده. مینی‌اپ رو ببند و دوباره باز کن.',
      marketIntel: 'آمار لحظه‌ای بازار',
      lowestMarket: 'کف قیمت بازار',
      avgMarket: 'میانگین بازار',
      lowestAuction: 'کف قیمت مزایده',
      activeCompeting: 'تعداد آگهی فعال',
      tapInspect: 'برای مشاهده و آمار کلیک کن ↗',
      showAddress: 'نمایش آدرس کیف پول',
      hideAddress: 'مخفی کردن آدرس',
      exploreTab: 'کاوش',
      exploreInNova: 'کاوش در نوا',
      planetShort: 'سیاره',
      universeShort: 'کهکشان',
      marketHoleShort: 'سیاه‌چاله',
      exploreDragHint: 'صفحه را ۳۶۰ درجه بکشید · روی اجرام کلیک کنید',
      exploreOrbitalHint: 'برای چرخش دید سه‌بعدی بکشید · اسکرول/زوم · نوار باکس‌ها قابل جابه‌جایی',
      downloadingAssets: 'دریافت پکیج سه‌بعدی فضا',
      compilingShaders: 'آماده‌سازی شیدرهای سه‌بعدی و نورپردازی',
      returnToSpace: 'فضای ۳۶۰°',
      planetTitle: 'سیاره نوا · اقتصاد زنده',
      cryptoMarketTitle: 'بازار زنده کریپتو',
      searchCoins: 'جست‌وجوی ارز (BTC, ETH, SOL, TON…)',
      allUsdPairs: 'تمام ارزهای بازار (USD)',
      allCoins: 'همه ارزها',
      rotateTitle: 'گوشی را به حالت افقی بچرخانید',
      rotateBody: 'برای ورود به محیط سه‌بعدی کاوش در نوا، لطفاً صفحه را به حالت افقی بچرخانید.',
      tryRotate: 'تلاش برای چرخش خودکار',
      live: 'زنده',
      enter: 'ورود',
      swipeToExplore: 'برای کاوش بکشید',
      welcomeUniverse: 'به دنیای نوا خوش آمدید',
      discoverTradeEarn: 'کشف کن. معامله کن. کسب کن.',
      planetCardTitle: 'Nova Planet',
      planetCardSub: 'برترین‌ها · آمار · دستاوردها',
      universeCardTitle: 'Nova Universe',
      universeCardSub: 'قیمت نوا · نمودار · تحلیل',
      marketCardTitle: 'Market',
      marketCardSub: 'بازار زنده کریپتو · Binance',
      qualityUltra: 'حداکثر',
      qualityBalanced: 'متعادل',
      qualitySmooth: 'روان',
      openChart: 'باز کردن نمودار',
      minimize: 'کوچک‌سازی',
      tourBtn: 'تور',
      pilotBtn: 'خلبانی',
      saveSnap: 'ذخیره عکس',
      exitPhoto: 'خروج',
      musicTitle: 'موسیقی کیهانی',
      volumeLabel: 'بلندی صدا',
      reactiveGlow: 'پالس حلقه‌ها با موسیقی',
      track0: 'ارگ افق رویداد',
      track1: 'پیانوی مداری',
      track2: 'اتساع زمان',
    }
  };

  const t = (key) => (tr[state.lang] && tr[state.lang][key]) || tr.en[key] || key;
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const fmt = (value) => {
    try {
      const text = String(value ?? '0.00');
      const [wholeRaw, fracRaw = '00'] = text.replace(/,/g, '').split('.');
      const neg = wholeRaw.startsWith('-');
      const whole = (neg ? wholeRaw.slice(1) : wholeRaw).replace(/^0+(?=\d)/, '') || '0';
      const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
      return `${neg ? '-' : ''}${grouped}.${(fracRaw + '00').slice(0, 2)}`;
    } catch { return '0.00'; }
  };
  const cents = (value) => {
    const text = String(value ?? '0').trim();
    if (!/^-?\d+(?:\.\d{1,2})?$/.test(text)) throw new Error('Enter a valid amount with up to 2 decimals.');
    const negative = text.startsWith('-');
    const [a, b = ''] = text.replace('-', '').split('.');
    const n = BigInt(a) * 100n + BigInt((b + '00').slice(0, 2));
    return negative ? -n : n;
  };
  const decimal = (c) => `${c < 0n ? '-' : ''}${(c < 0n ? -c : c) / 100n}.${String((c < 0n ? -c : c) % 100n).padStart(2, '0')}`;
  const feeCalc = (base, percent, cap) => {
    const pct = cents(percent);
    const raw = (cents(base) * pct + 5000n) / 10000n;
    const max = cents(cap);
    return decimal(raw > max ? max : raw);
  };
  const uuid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}-${Math.random().toString(16).slice(2)}`);

  function animateNumber(el, target, {decimals = 2, suffix = '', duration = 480} = {}) {
    if (!el) return;
    const next = Number(target);
    if (!Number.isFinite(next)) return;
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    const prev = Number(el.dataset.numericTarget ?? next);
    el.dataset.numericTarget = String(next);
    if (reduced || Math.abs(next - prev) < 0.005 || !el.textContent.trim()) {
      el.textContent = `${fmt(next.toFixed(decimals))}${suffix}`;
      return;
    }
    const start = performance.now();
    const frame = (now) => {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      const current = prev + (next - prev) * eased;
      el.textContent = `${fmt(current.toFixed(decimals))}${suffix}`;
      if (p < 1) requestAnimationFrame(frame);
      else el.textContent = `${fmt(next.toFixed(decimals))}${suffix}`;
    };
    requestAnimationFrame(frame);
  }

  let sfxContext = null;
  function playSfx(kind = 'tap') {
    try {
      if (window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches) return;
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      if (!AudioContextClass) return;
      sfxContext ||= new AudioContextClass();
      if (sfxContext.state === 'suspended') sfxContext.resume().catch(() => {});
      const now = sfxContext.currentTime;
      if (kind === 'daily') {
        [523.25, 659.25, 783.99, 1046.5].forEach((freq, idx) => {
          const osc = sfxContext.createOscillator();
          const gain = sfxContext.createGain();
          const t0 = now + idx * 0.075;
          osc.type = 'triangle';
          osc.frequency.setValueAtTime(freq, t0);
          gain.gain.setValueAtTime(0.0001, t0);
          gain.gain.exponentialRampToValueAtTime(0.11, t0 + 0.02);
          gain.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.34);
          osc.connect(gain); gain.connect(sfxContext.destination);
          osc.start(t0); osc.stop(t0 + 0.36);
        });
        return;
      }
      if (kind === 'club') {
        [440, 554.37, 659.25, 880].forEach((freq, idx) => {
          const osc = sfxContext.createOscillator();
          const gain = sfxContext.createGain();
          const t0 = now + idx * 0.065;
          osc.type = 'sine';
          osc.frequency.setValueAtTime(freq, t0);
          gain.gain.setValueAtTime(0.0001, t0);
          gain.gain.exponentialRampToValueAtTime(0.09, t0 + 0.018);
          gain.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.3);
          osc.connect(gain); gain.connect(sfxContext.destination);
          osc.start(t0); osc.stop(t0 + 0.32);
        });
        return;
      }
      const presets = {
        tap: [620, 0.045, 'sine'], safe: [840, 0.11, 'triangle'], bomb: [105, 0.32, 'sawtooth'],
        win: [980, 0.2, 'triangle'], peg: [520, 0.035, 'sine'], spin: [180, 0.22, 'sawtooth'],
        stop: [430, 0.09, 'triangle'], jackpot: [1320, 0.42, 'triangle'], lose: [145, 0.28, 'square'],
        open: [740, 0.24, 'sine']
      };
      const [freq, duration, type] = presets[kind] || presets.tap;
      const osc = sfxContext.createOscillator();
      const gain = sfxContext.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, now);
      if (kind === 'spin') osc.frequency.exponentialRampToValueAtTime(70, now + duration);
      if (kind === 'bomb' || kind === 'lose') osc.frequency.exponentialRampToValueAtTime(42, now + duration);
      if (kind === 'jackpot') osc.frequency.exponentialRampToValueAtTime(1900, now + duration);
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(kind === 'peg' ? 0.045 : 0.12, now + 0.012);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + duration);
      osc.connect(gain); gain.connect(sfxContext.destination);
      osc.start(now); osc.stop(now + duration + 0.02);
    } catch (_) { /* Audio is optional; gameplay must never depend on SFX. */ }
  }

  async function api(path, options = {}) {
    const headers = {'Content-Type': 'application/json', 'X-Telegram-Init-Data': state.initData, ...(options.headers || {})};
    const response = await fetch(path, {...options, headers, credentials: 'same-origin'});
    let data = {};
    try { data = await response.json(); } catch { /* no JSON response */ }
    if (!response.ok) {
      const message = data.detail || data.message || `Request failed (${response.status})`;
      if (response.status === 401) showFatal(t('sessionExpired'));
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  function toast(message, kind = 'success') {
    const root = $('#toastRoot');
    const el = document.createElement('div');
    el.className = `toast ${kind}`;
    el.textContent = message;
    root.appendChild(el);
    setTimeout(() => el.remove(), 3200);
  }

  function showFatal(message) {
    $('#boot').classList.remove('done', 'hidden');
    $('#boot').innerHTML = `<div class="boot-orbit"><div class="boot-core">✦</div></div><div class="boot-brand">NOVA</div><div class="boot-caption">${esc(message)}</div><button class="primary-button" style="margin-top:22px" onclick="location.reload()">Reload</button>`;
  }

  const PALETTES = {
    violet: {en: 'Nova Violet', fa: 'بنفش نوا', colors: ['#a18aff', '#5a86ff', '#4fe3e8'], bg: '#080c1c'},
    ocean: {en: 'Deep Ocean', fa: 'آبی اقیانوسی', colors: ['#3ec6f8', '#356df2', '#5ff2dc'], bg: '#061121'},
    emerald: {en: 'Emerald', fa: 'سبز زمردی', colors: ['#3cd99e', '#1b9a84', '#6af2e0'], bg: '#061513'},
    rose: {en: 'Rose Quartz', fa: 'رز کوارتز', colors: ['#f57db8', '#9b6df2', '#78c7ff'], bg: '#140a1a'},
    amber: {en: 'Amber Glow', fa: 'کهربایی', colors: ['#f5ad42', '#e06d42', '#58d8cf'], bg: '#140e08'},
  };

  function syncChromeColors() {
    const theme = document.body.dataset.theme === 'light' ? 'light' : 'dark';
    const pal = PALETTES[document.body.dataset.palette] || PALETTES.violet;
    const header = theme === 'dark' ? pal.bg : '#ebeaff';
    const bg = theme === 'dark' ? pal.bg : '#f1efff';
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', header);
    tg?.setHeaderColor?.(header);
    tg?.setBackgroundColor?.(bg);
  }

  function setPalette(name, notify = false) {
    const palette = PALETTES[name] ? name : 'violet';
    document.body.dataset.palette = palette;
    localStorage.setItem('nova-palette', palette);
    syncChromeColors();
    state.space3D?.setThemePalette?.(document.body.dataset.theme, palette);
    if (state.page === 'wallet' && state.wallet) {
      const totalCents = cents(state.wallet.balance || 0) + cents(state.wallet.locked_balance || 0);
      renderWalletChart(totalCents, state.wallet.recent_transactions || []);
    }
    if (notify) toast(t('paletteApplied'));
  }

  function setTheme(theme) {
    document.body.dataset.theme = theme === 'light' ? 'light' : 'dark';
    localStorage.setItem('nova-theme', document.body.dataset.theme);
    $('#themeButton').textContent = document.body.dataset.theme === 'dark' ? '◐' : '☼';
    syncChromeColors();
    state.space3D?.setThemePalette?.(document.body.dataset.theme, document.body.dataset.palette || 'violet');
    if (state.page === 'wallet' && state.wallet) {
      const totalCents = cents(state.wallet.balance || 0) + cents(state.wallet.locked_balance || 0);
      renderWalletChart(totalCents, state.wallet.recent_transactions || []);
    }
  }

  function setLanguage(lang) {
    state.lang = lang === 'fa' ? 'fa' : 'en';
    localStorage.setItem('nova-lang', state.lang);
    document.documentElement.lang = state.lang;
    document.body.dir = state.lang === 'fa' ? 'rtl' : 'ltr';
    document.querySelectorAll('[data-i18n]').forEach(el => {
      const key = el.dataset.i18n;
      if (tr[state.lang][key]) el.textContent = tr[state.lang][key];
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
      const key = el.dataset.i18nPlaceholder;
      if (tr[state.lang][key]) el.placeholder = tr[state.lang][key];
    });
    $('#languageButton').textContent = 'EN / فارسی';
    syncFilterTriggerLabels();
  }

  function avatarFallback(name) {
    return `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120"><defs><linearGradient id="g"><stop stop-color="#9d8aff"/><stop offset="1" stop-color="#5ce0e6"/></linearGradient></defs><rect width="120" height="120" rx="28" fill="url(#g)"/><text x="60" y="73" text-anchor="middle" font-family="Arial" font-size="48" font-weight="bold" fill="white">${(name || 'N').trim().charAt(0).toUpperCase()}</text></svg>`)}`;
  }

  function userPhoto() {
    return state.user?.photo_url || `/api/telegram-avatar/${state.user?.id}`;
  }

  /* ── 3D Cosmic Engine + Lightweight 2D WebGL Fallback ───────────────── */
  function init2DFallbackStarfield(canvas) {
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    let width = 0, height = 0, dpr = 1;
    let rafId = null;
    let scrollTarget = window.scrollY || 0;
    let scrollSmooth = scrollTarget;

    const stars = Array.from({length: 92}, (_, idx) => ({
      x: Math.random(),
      y: Math.random(),
      z: 0.25 + Math.random() * 0.95,
      r: 0.65 + Math.random() * 1.65,
      twinkle: Math.random() * Math.PI * 2,
      hueShift: idx % 3,
    }));

    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 1.75);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw(0);
    }

    function draw(time) {
      if (!width || !height) return;
      ctx.clearRect(0, 0, width, height);
      const isLight = document.body.dataset.theme === 'light';
      const pal = PALETTES[document.body.dataset.palette] || PALETTES.violet;
      scrollSmooth += (scrollTarget - scrollSmooth) * 0.08;
      const tSec = time * 0.001;

      const orbY1 = height * 0.22 - (scrollSmooth * 0.11) % (height * 0.5);
      const orbY2 = height * 0.72 - (scrollSmooth * 0.07) % (height * 0.4);
      const g1 = ctx.createRadialGradient(width * 0.18, orbY1, 0, width * 0.18, orbY1, Math.max(width, height) * 0.42);
      g1.addColorStop(0, isLight ? `${pal.colors[0]}1f` : `${pal.colors[0]}24`);
      g1.addColorStop(1, 'transparent');
      ctx.fillStyle = g1;
      ctx.fillRect(0, 0, width, height);

      const g2 = ctx.createRadialGradient(width * 0.84, orbY2, 0, width * 0.84, orbY2, Math.max(width, height) * 0.38);
      g2.addColorStop(0, isLight ? `${pal.colors[2]}19` : `${pal.colors[2]}1e`);
      g2.addColorStop(1, 'transparent');
      ctx.fillStyle = g2;
      ctx.fillRect(0, 0, width, height);

      for (let i = 0; i < stars.length; i++) {
        const s = stars[i];
        const px = ((s.x * width) + Math.sin(tSec * 0.18 * s.z + s.twinkle) * 6 * s.z + width) % width;
        const pyRaw = (s.y * height) - (scrollSmooth * 0.22 * s.z) - (tSec * 4.5 * s.z);
        const py = ((pyRaw % height) + height) % height;
        const pulse = reduced ? 0.68 : 0.42 + 0.58 * (0.5 + 0.5 * Math.sin(tSec * (1.2 + s.z) + s.twinkle));
        const alpha = (isLight ? 0.22 : 0.75) * pulse * s.z;
        const color = s.hueShift === 0 ? (isLight ? pal.colors[0] : '#ffffff') : pal.colors[s.hueShift === 1 ? 0 : 2];

        ctx.globalAlpha = alpha;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(px, py, s.r * (0.65 + s.z * 0.45), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    }

    const tick = (time) => {
      draw(time);
      if (!reduced && !document.hidden) rafId = requestAnimationFrame(tick);
      else rafId = null;
    };

    window.addEventListener('scroll', () => { scrollTarget = window.scrollY || 0; if (reduced) draw(0); }, {passive: true});
    window.addEventListener('resize', resize, {passive: true});
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden && !reduced && !rafId) rafId = requestAnimationFrame(tick);
      if (document.hidden && rafId) { cancelAnimationFrame(rafId); rafId = null; }
    });

    resize();
    if (!reduced && !document.hidden) rafId = requestAnimationFrame(tick);
  }

  async function initSpaceCanvas() {
    const canvas = $('#novaSpaceCanvas');
    if (!canvas) return;
    try {
      const mod = await import('/static/nova-3d.js?v=20261218-7.0.0');
      const engine = mod?.initNova3D?.();
      if (engine) {
        state.space3D = engine;
        engine.setThemePalette(document.body.dataset.theme || 'dark', document.body.dataset.palette || 'violet');
        engine.setPage(state.page || 'home');
        if (state.page === 'explore') engine.setPaused?.(true);
        return;
      }
    } catch (err) {
      console.warn('3D scene fallback activated:', err);
    }
    init2DFallbackStarfield(canvas);
  }

  /* ── Init & User Chrome ─────────────────────────────────────────────── */
  async function init() {
    initSpaceCanvas();
    const theme = localStorage.getItem('nova-theme') || 'dark';
    setTheme(theme);
    setPalette(localStorage.getItem('nova-palette') || 'violet');
    setLanguage(state.lang);
    tg?.ready?.();
    tg?.expand?.();
    if (!state.initData) { showFatal(t('unverified')); return; }

    try {
      const boot = await api('/api/bootstrap');
      state.user = boot.user;
      state.wallet = boot.wallet;
      state.rarities = boot.rarities || [];
      state.marketplaceAllowedRarities = (boot.marketplace_allowed_rarities || []).map(Number);
      state.auctionAllowedRarities = (boot.auction_allowed_rarities || []).map(Number);
      const publicSettings = await api('/api/public-settings').catch(() => ({}));
      state.settings = publicSettings || {};

      renderUser();
      syncFilterTriggerLabels();
      if (state.user.is_owner) $('#controlTile').classList.remove('hidden');

      loadShowcase().catch(() => {});

      $('#boot').classList.add('done');
      $('#app').classList.remove('hidden');
      setTimeout(() => $('#boot').classList.add('hidden'), 520);
      startCountdownTicker();
      tg?.BackButton?.onClick?.(() => navigateBack());

      const startParam = boot.start_param || '';
      if (startParam.startsWith('payto_')) {
        const address = startParam.slice(6);
        showPage('wallet', false);
        setTimeout(() => openTransferModal(address), 350);
      }
    } catch (error) {
      showFatal(error.message || t('sessionExpired'));
    }
  }

  function renderUser() {
    const name = [state.user?.first_name, state.user?.last_name].filter(Boolean).join(' ') || 'Player';
    $('#userName').textContent = name;
    $('#userHandle').textContent = state.user?.username ? `@${state.user.username}` : `ID ${state.user?.id}`;
    const img = $('#userAvatar');
    img.src = userPhoto();
    img.onerror = () => { img.onerror = null; img.src = avatarFallback(name); };
    animateNumber($('#homeBalance'), Number(state.wallet?.balance || 0));
    const addr = String(state.wallet?.wallet_address || 'nova_—');
    $('#walletShort').textContent = addr.length > 10 ? `${addr.slice(0, 7)}••••${addr.slice(-4)}` : addr;
  }

  /* ── Home Rarity Art Showcase ───────────────────────────────────────── */
  function stopShowcaseTimer() {
    if (state.showcase.timer) { clearInterval(state.showcase.timer); state.showcase.timer = null; }
  }
  function startShowcaseTimer() {
    stopShowcaseTimer();
    if ((state.showcase.cards || []).length <= 1) return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches) return;
    state.showcase.timer = setInterval(() => {
      if (state.page !== 'home' || document.hidden || $('#modalRoot')?.innerHTML.trim()) return;
      stepShowcase(1);
    }, 5200);
  }
  function stepShowcase(delta) {
    const cards = state.showcase.cards || [];
    if (!cards.length) return;
    state.showcase.index = (state.showcase.index + delta + cards.length) % cards.length;
    renderShowcaseCard();
  }
  function renderShowcaseCard() {
    const panel = $('#homeShowcase');
    const stage = $('#showcaseStage');
    const dots = $('#showcaseDots');
    const cards = state.showcase.cards || [];
    if (!panel || !stage || !dots) return;
    if (!cards.length) {
      panel.classList.add('hidden');
      stopShowcaseTimer();
      return;
    }
    panel.classList.remove('hidden');
    const rarity = state.showcase.rarity || {};
    const titleEl = $('#showcaseRarityTitle');
    if (titleEl) titleEl.textContent = `${rarity.emoji || '✧'} ${rarity.name || t('featuredRarity')}`;

    const card = cards[state.showcase.index] || cards[0];
    const r = card.rarity || rarity || {};
    stage.innerHTML = `
      <div class="showcase-card" data-action="inspect-showcase" data-id="${Number(card.character_id)}" role="button" tabindex="0">
        <div class="showcase-foil"></div>
        <div class="showcase-thumb-wrap">
          <img src="${cardImage(card.character_id)}" alt="${esc(card.name)}" onerror="this.onerror=null;this.src='${avatarFallback(card.name)}'" />
        </div>
        <div class="showcase-info">
          <span class="showcase-rarity-pill">${esc(r.emoji || '✧')} ${esc(r.name || 'Rare')}</span>
          <h3>${esc(card.name)}</h3>
          <div class="showcase-meta">
            <span>#${Number(card.character_id)}</span>
            <span>${esc(t('totalGathers'))}: <strong>${Number(card.total_gathers || 0).toLocaleString()}</strong></span>
          </div>
          <span class="showcase-hint">${esc(t('tapInspect'))}</span>
        </div>
      </div>`;

    const cardEl = stage.querySelector('.showcase-card');
    if (cardEl && !window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches) {
      cardEl.addEventListener('pointermove', (e) => {
        const rect = cardEl.getBoundingClientRect();
        const x = (e.clientX - rect.left) / rect.width - 0.5;
        const y = (e.clientY - rect.top) / rect.height - 0.5;
        cardEl.style.transform = `perspective(900px) rotateX(${(-y * 8).toFixed(2)}deg) rotateY(${(x * 10).toFixed(2)}deg) translateY(-2px)`;
      });
      cardEl.addEventListener('pointerleave', () => { cardEl.style.transform = ''; });
    }

    dots.innerHTML = cards.length > 1 ? cards.map((_, idx) =>
      `<button type="button" class="showcase-dot ${idx === state.showcase.index ? 'active' : ''}" data-action="showcase-dot" data-index="${idx}" aria-label="Card ${idx + 1}"></button>`
    ).join('') : '';
  }

  async function loadShowcase() {
    try {
      const data = await api('/api/showcase-cards');
      state.showcase.rarity = data.rarity || null;
      state.showcase.cards = data.cards || [];
      state.showcase.index = 0;
      renderShowcaseCard();
      startShowcaseTimer();
    } catch (_) {
      $('#homeShowcase')?.classList.add('hidden');
    }
  }

  async function inspectShowcaseCard(characterId) {
    const localCard = (state.showcase.cards || []).find(c => Number(c.character_id) === Number(characterId));
    openModal(localCard?.name || `Card #${characterId}`, `<div class="loading-line">${esc(t('loading'))}</div>`, `<button class="outline-button" data-action="close-modal">${esc(t('close'))}</button>`);
    try {
      const data = await api(`/api/cards/${Number(characterId)}/market-stats`);
      const r = data.rarity || {};
      const range = data.price_range || {};
      openModal(data.name || `Card #${characterId}`, `
        <div class="detail-card-hero">
          <img src="${cardImage(data.character_id)}" onerror="this.onerror=null;this.src='${avatarFallback(data.name)}'"/>
          <div>
            <h3>${esc(data.name)}</h3>
            <p>${esc(r.emoji || '✧')} ${esc(r.name || '—')}</p>
            <p>Card ID: <b>#${Number(data.character_id)}</b></p>
            <p>${esc(t('totalGathers'))}: <b>${Number(data.total_gathers || 0).toLocaleString()}</b></p>
          </div>
        </div>
        <div class="detail-grid">
          <div><small>${esc(t('minimum'))}</small><strong>${fmt(range.min || 0)} NOVA</strong></div>
          <div><small>${esc(t('maximum'))}</small><strong>${range.max == null ? '—' : fmt(range.max) + ' NOVA'}</strong></div>
        </div>
        ${renderMarketIntelHtml(data.market_stats)}
      `, `<button class="outline-button" data-action="close-modal">${esc(t('close'))}</button>`);
    } catch (e) {
      toast(e.message, 'error');
      closeModal();
    }
  }

  /* ── Navigation & Modals ────────────────────────────────────────────── */
  function showPage(page, push = true) {
    if (push && state.page !== page) state.history.push(state.page);
    const previousPage = state.page;
    state.page = page;
    document.body.classList.toggle('is-club-view', page === 'vip');
    document.body.classList.toggle('is-explore-view', page === 'explore');
    $$('.page').forEach(x => x.classList.remove('active-page'));
    const pageEl = $(`#${page}Page`);
    if (pageEl) {
      pageEl.dataset.navigation = push ? 'forward' : (previousPage === page ? 'tab' : 'back');
      pageEl.classList.add('active-page');
    }
    const navGroup = ['singleGames', 'twoPlayerGames', 'mines', 'slot', 'plinko'].includes(page) ? 'games'
      : ['daily', 'lootbox', 'airdrops', 'vip', 'control'].includes(page) ? 'home' : page;
    $$('.bottom-nav button').forEach(x => x.classList.toggle('active', x.dataset.navTab === navGroup));
    state.space3D?.setPage?.(page);
    state.space3D?.setPaused?.(page === 'explore');
    if (page !== 'wallet' && state.walletChartFx?.stop) state.walletChartFx.stop();
    if (page === 'explore') enterExplorePage();
    else if (previousPage === 'explore') leaveExplorePage();
    tg?.BackButton?.show?.();
    if (page === 'home') tg?.BackButton?.hide?.();
    if (page === 'wallet') loadWallet();
    if (page === 'marketplace') resetMarketplace();
    if (page === 'auction') resetAuctions();
    if (page === 'daily') loadDaily();
    if (page === 'lootbox') loadLootbox();
    if (page === 'vip') loadClub();
    if (page === 'slot') loadSlotRules();
    if (page === 'mines') loadMines();
    if (page === 'plinko') loadPlinko();
    if (page === 'leaderboard') loadLeaderboard('wealth');
    if (page === 'control' && state.user?.is_owner) loadControlPanel();
    if (page === 'control' && !state.user?.is_owner) showPage('home', false);
  }

  function navigateBack() {
    closeModal();
    const previous = state.history.pop();
    showPage(previous || 'home', false);
  }

  function restoreOwnerSectionModal() {
    const current = state.ownerSectionModal;
    if (current?.placeholder?.parentNode) current.placeholder.parentNode.replaceChild(current.body, current.placeholder);
    state.ownerSectionModal = null;
  }

  function openModal(title, body, actions = '') {
    if (state.ownerSectionModal?.placeholder?.parentNode) {
      state.ownerReturnSection = state.ownerSectionModal.placeholder.parentNode.closest('.owner-section') || null;
    }
    restoreOwnerSectionModal();
    $('#modalRoot').innerHTML = `<div class="modal-backdrop" data-action="modal-backdrop"><div class="modal-card" role="dialog" aria-modal="true"><div class="modal-head"><h2>${esc(title)}</h2><button class="modal-close" data-action="close-modal">×</button></div><div class="modal-body">${body}</div>${actions ? `<div class="modal-actions">${actions}</div>` : ''}</div></div>`;
  }

  function closeModal() {
    restoreOwnerSectionModal();
    $('#modalRoot').innerHTML = '';
    const returnSection = state.ownerReturnSection;
    state.ownerReturnSection = null;
    if (returnSection?.isConnected) openOwnerSection(returnSection);
  }

  function openPaletteModal() {
    const choices = Object.entries(PALETTES).map(([id, palette]) => {
      const name = palette[state.lang] || palette.en;
      return `
        <button class="palette-choice ${document.body.dataset.palette === id ? 'selected' : ''}" data-action="select-palette" data-palette="${id}">
          <span class="palette-preview-card" style="--p-bg:${palette.bg};--p-a:${palette.colors[0]};--p-b:${palette.colors[1]};--p-c:${palette.colors[2]}">
            <span class="palette-preview-bar"><span></span><i></i></span>
            <span class="palette-preview-chip"></span>
          </span>
          <span class="palette-choice-copy">
            <strong>${esc(name)}</strong>
            <small>${id === 'violet' ? '✦ NOVA DEFAULT' : id.toUpperCase()}</small>
            <span class="palette-swatches">${palette.colors.map(color => `<i style="--swatch:${color}"></i>`).join('')}</span>
          </span>
          <span class="palette-check">✓</span>
        </button>`;
    }).join('');
    openModal(t('colorPalette'), `<p class="modal-copy">${esc(t('choosePalette'))}</p><div class="palette-grid">${choices}</div>`);
  }

  function openOwnerSection(details) {
    const body = details.querySelector('.owner-section-body');
    if (!body) return;
    const heading = details.querySelector('h2')?.textContent?.trim() || 'Control Panel';
    const placeholder = document.createComment('owner-section-home');
    body.replaceWith(placeholder);
    openModal(heading, '<div id="ownerSectionModalContent"></div>');
    $('#ownerSectionModalContent').append(body);
    state.ownerSectionModal = {body, placeholder};
  }

  function openPickerModal({title, options, value, onSelect}) {
    const listHtml = options.map((opt, idx) => `
      <button type="button" class="picker-option ${String(opt.value) === String(value) ? 'selected' : ''}" data-picker-idx="${idx}" style="animation-delay:${Math.min(idx * 24, 180)}ms">
        <span class="picker-option-main">
          <strong>${esc(opt.label)}</strong>
          ${opt.sub ? `<small>${esc(opt.sub)}</small>` : ''}
        </span>
        <span class="picker-option-check">✓</span>
      </button>`).join('');
    openModal(title, `<div class="picker-sheet-list">${listHtml}</div>`, `<button class="outline-button" data-action="close-modal">${esc(t('close'))}</button>`);
    $$('#modalRoot .picker-option').forEach(btn => {
      btn.addEventListener('click', () => {
        const chosen = options[Number(btn.dataset.pickerIdx)];
        closeModal();
        if (chosen) onSelect(chosen.value, chosen);
      });
    });
  }

  /* ── Swipe Confirm ──────────────────────────────────────────────────── */
  function swipeConfirmMarkup(id, label = 'Swipe to confirm') {
    return `<div class="swipe-confirm" role="group" aria-label="${esc(label)}"><span class="swipe-confirm-label">${esc(label)}</span><button id="${esc(id)}" class="swipe-confirm-knob" type="button" aria-label="${esc(label)}"><span class="swipe-confirm-arrows" aria-hidden="true">»</span></button></div>`;
  }

  function attachSwipeConfirm(id, onConfirm) {
    const handle = document.getElementById(id);
    const track = handle?.closest('.swipe-confirm');
    if (!handle || !track) return;
    let pointerId = null, startX = 0, progress = 0, running = false, thresholdHaptic = false;
    const isRTL = () => document.body.dir === 'rtl';
    const travelDistance = () => Math.max(0, track.getBoundingClientRect().width - handle.getBoundingClientRect().width - 12);
    const setProgress = (value, animate = false) => {
      progress = Math.max(0, Math.min(1, value));
      track.classList.toggle('swipe-returning', animate);
      track.style.setProperty('--swipe-progress', `${progress * 100}%`);
      track.style.setProperty('--swipe-knob-x', `${travelDistance() * progress}px`);
    };
    const haptic = (duration = 9) => { try { navigator.vibrate?.(duration); } catch (_) {} };
    const reset = () => { pointerId = null; thresholdHaptic = false; setProgress(0, true); };
    const runConfirm = async () => {
      if (running) return;
      running = true; handle.disabled = true;
      const modalBody = track.closest('.modal-card')?.querySelector('.modal-body');
      modalBody?.querySelector('.modal-error-banner')?.remove();
      const labelEl = track.querySelector('.swipe-confirm-label');
      if (labelEl) labelEl.textContent = t('confirming');
      haptic(18);
      try { await onConfirm(); }
      catch (error) {
        const msg = error.message || 'Confirmation failed';
        toast(msg, 'error');
        if (modalBody) {
          const banner = document.createElement('div');
          banner.className = 'modal-error-banner';
          banner.textContent = msg;
          modalBody.appendChild(banner);
          banner.scrollIntoView({block: 'nearest', behavior: 'smooth'});
        }
        handle.disabled = false; running = false;
        if (labelEl) labelEl.textContent = handle.getAttribute('aria-label') || 'Swipe to confirm';
        reset();
      }
    };
    handle.addEventListener('pointerdown', event => {
      if (running || handle.disabled || event.button > 0) return;
      event.preventDefault();
      pointerId = event.pointerId; startX = event.clientX; thresholdHaptic = false;
      track.classList.remove('swipe-returning');
      try { handle.setPointerCapture(pointerId); } catch (_) {}
      haptic(8);
    });
    handle.addEventListener('pointermove', event => {
      if (pointerId === null || event.pointerId !== pointerId || running) return;
      const delta = isRTL() ? startX - event.clientX : event.clientX - startX;
      const travel = travelDistance();
      const next = travel ? Math.max(0, Math.min(1, delta / travel)) : 0;
      setProgress(next);
      if (next >= 0.90 && !thresholdHaptic) { thresholdHaptic = true; haptic(16); }
      if (next < 0.84) thresholdHaptic = false;
    });
    const finishPointer = async event => {
      if (pointerId === null || event.pointerId !== pointerId) return;
      const complete = progress >= 0.90;
      pointerId = null;
      if (complete) await runConfirm(); else reset();
    };
    handle.addEventListener('pointerup', finishPointer);
    handle.addEventListener('pointercancel', reset);
    handle.addEventListener('lostpointercapture', () => { if (!running && pointerId !== null) reset(); });
    handle.addEventListener('click', event => { if (event.detail === 0 && !running && !handle.disabled) runConfirm(); else event.preventDefault(); });
  }

  function confirmModal(title, copy, onConfirm, confirmText = t('confirm'), danger = false, copyIsHtml = false) {
    const sliderId = `swipe-${Math.random().toString(36).slice(2, 9)}`;
    const copyMarkup = copyIsHtml ? copy : `<p class="modal-copy">${esc(copy)}</p>`;
    openModal(title, copyMarkup, `<button class="outline-button" data-action="close-modal">${esc(t('cancel'))}</button>${swipeConfirmMarkup(sliderId, danger ? t('swipeIrreversible') : `${confirmText} · ${t('swipeToConfirm')}`)}`);
    attachSwipeConfirm(sliderId, onConfirm);
  }

  /* ── Wallet, Privacy Toggle, SVG Balance Chart & Transactions ───────── */
  function maskWalletAddress(addr) {
    const s = String(addr || 'nova_—');
    if (s.length <= 12) return 'nova_••••••••';
    return `${s.slice(0, 6)}••••••••••••••••${s.slice(-4)}`;
  }

  function renderWalletAddress() {
    const el = $('#walletAddress');
    const btn = $('#walletRevealBtn');
    const addr = state.wallet?.wallet_address || 'nova_—';
    if (!el) return;
    const shown = Boolean(state.walletAddressRevealed);
    el.textContent = shown ? addr : maskWalletAddress(addr);
    el.classList.toggle('is-masked', !shown);
    if (btn) {
      btn.textContent = shown ? '◡' : '👁';
      btn.setAttribute('aria-label', shown ? t('hideAddress') : t('showAddress'));
      btn.setAttribute('title', shown ? t('hideAddress') : t('showAddress'));
    }
  }

  function txMeta(r) {
    const type = String(r?.type || 'transaction');
    const labels = {
      transfer_in: state.lang === 'fa' ? 'انتقال دریافتی' : 'Transfer received',
      transfer_out: state.lang === 'fa' ? 'انتقال ارسالی' : 'Transfer sent',
      daily_reward: state.lang === 'fa' ? 'جایزه روزانه' : 'Daily Reward',
      airdrop: state.lang === 'fa' ? 'کد هدیه' : 'Airdrop reward',
      market_buy: state.lang === 'fa' ? 'خرید از بازار' : 'Marketplace purchase',
      market_sale: state.lang === 'fa' ? 'فروش در بازار' : 'Marketplace sale',
      auction_win: state.lang === 'fa' ? 'برنده مزایده' : 'Auction won',
      auction_sale: state.lang === 'fa' ? 'فروش مزایده' : 'Auction sale',
      admin_give: state.lang === 'fa' ? 'افزایش سیستمی' : 'Admin mint',
      admin_burn: state.lang === 'fa' ? 'انتقال به خزانه' : 'Moved to Treasury',
      treasury_transfer: state.lang === 'fa' ? 'واریز از خزانه' : 'Treasury transfer',
      lootbox_open: state.lang === 'fa' ? 'باز کردن لوت‌باکس' : 'LootBox opening',
      lootbox_reward: state.lang === 'fa' ? 'جایزه لوت‌باکس' : 'LootBox NOVA reward',
      mines_round: state.lang === 'fa' ? 'دور بازی Mines' : 'Mines round',
      plinko_round: state.lang === 'fa' ? 'دور بازی Plinko' : 'Plinko round',
      slot_round: state.lang === 'fa' ? 'دور بازی Slot' : 'Slot round',
      mines_bet: 'Mines bet',
      mines_payout: 'Mines cashout',
      plinko_bet: 'Plinko bet',
      plinko_payout: 'Plinko payout',
      nova_club_purchase: state.lang === 'fa' ? 'خرید باشگاه نوا' : 'Nova Club pass',
      club_login_reward: state.lang === 'fa' ? 'جایزه ورود باشگاه' : 'Club login reward',
      cashback_withdraw: state.lang === 'fa' ? 'برداشت کش‌بک' : 'Cashback withdrawal',
    };
    let delta = 0n;
    try {
      if (['mines_round', 'plinko_round', 'slot_round'].includes(type)) {
        if (r.net != null) delta = cents(r.net);
        else if (r.result === 'loss') delta = -cents(r.amount || 0);
        else if (r.result === 'win') delta = cents(r.amount || 0);
      } else if (['transfer_out', 'market_buy', 'auction_win', 'admin_burn', 'lootbox_open', 'mines_bet', 'plinko_bet', 'nova_club_purchase'].includes(type)) {
        delta = -cents(r.amount || 0);
      } else {
        delta = cents(r.amount || 0);
      }
    } catch { delta = 0n; }

    const negative = delta < 0n;
    const neutral = delta === 0n;
    const absDisplay = fmt(decimal(negative ? -delta : delta));
    let sub = r.at ? new Date(r.at).toLocaleString() : '—';
    if (r.peer_id) sub += ` · ID ${r.peer_id}`;
    else if (r.character_id) sub += ` · #${r.character_id}`;
    else if (r.mode) sub += ` · ${String(r.mode).toUpperCase()}`;
    else if (r.risk) sub += ` · ${String(r.risk).toUpperCase()}`;
    else if (r.score != null) sub += ` · #${r.score}`;
    return {
      label: labels[type] || type.replaceAll('_', ' '),
      delta,
      negative,
      neutral,
      sign: neutral ? '' : (negative ? '−' : '+'),
      absDisplay,
      sub,
    };
  }

  function stopWalletChartParticles() {
    if (state.walletChartFx?.rafId) {
      cancelAnimationFrame(state.walletChartFx.rafId);
      state.walletChartFx.rafId = null;
    }
  }

  function startWalletChartParticles(coords, segments, isNegative) {
    stopWalletChartParticles();
    const canvas = $('#walletChartFx');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    const pal = PALETTES[document.body.dataset.palette] || PALETTES.violet;
    const neonPrimary = isNegative ? '#ff7d91' : pal.colors[2];
    const neonSecondary = isNegative ? '#f5cd79' : pal.colors[0];

    const W_LOGICAL = 320, H_LOGICAL = 112;
    const particles = Array.from({length: 16}, (_, idx) => ({
      t: idx / 16,
      speed: 0.055 + (idx % 4) * 0.015,
      yOffset: ((idx % 5) - 2) * 3.8,
      phase: idx * 0.9,
      size: 1.4 + (idx % 3) * 0.65,
      useAlt: idx % 2 === 1,
    }));

    function cubicAt(seg, u) {
      const m = 1 - u;
      const x = m * m * m * seg.x0 + 3 * m * m * u * seg.cp1x + 3 * m * u * u * seg.cp2x + u * u * u * seg.x1;
      const y = m * m * m * seg.y0 + 3 * m * m * u * seg.cp1y + 3 * m * u * u * seg.cp2y + u * u * u * seg.y1;
      return {x, y};
    }

    function sampleCurve(normT) {
      if (!segments.length) return coords[0] || {x: 160, y: 56};
      const scaled = Math.max(0, Math.min(segments.length - 0.0001, normT * segments.length));
      const idx = Math.floor(scaled);
      return cubicAt(segments[idx], scaled - idx);
    }

    function syncSize() {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return null;
      const dpr = Math.min(window.devicePixelRatio || 1, 1.75);
      const cw = Math.max(1, Math.round(rect.width * dpr));
      const ch = Math.max(1, Math.round(rect.height * dpr));
      if (canvas.width !== cw || canvas.height !== ch) {
        canvas.width = cw;
        canvas.height = ch;
      }
      ctx.setTransform(rect.width * dpr / W_LOGICAL, 0, 0, rect.height * dpr / H_LOGICAL, 0, 0);
      return true;
    }

    const fxState = {
      rafId: null,
      stop: stopWalletChartParticles,
    };
    state.walletChartFx = fxState;

    function drawFrame(now) {
      if (document.hidden || state.page !== 'wallet' || state.walletChartFx !== fxState) {
        fxState.rafId = null;
        return;
      }
      if (!syncSize()) {
        fxState.rafId = requestAnimationFrame(drawFrame);
        return;
      }
      const sec = now * 0.001;
      ctx.clearRect(0, 0, W_LOGICAL, H_LOGICAL);

      // Gentle bounded vertical float synced smoothly with CSS breath
      const chartFloatY = Math.sin((sec * Math.PI * 2) / 4.4) * -1.4;

      // Floating luminous neon particles hugging the trajectory region safely inside [10..H-10]
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        const prog = (p.t + sec * p.speed) % 1;
        const pt = sampleCurve(prog);
        const bobY = p.yOffset + Math.sin(sec * 2.1 + p.phase) * 3.2;
        const px = pt.x;
        const py = Math.max(10, Math.min(H_LOGICAL - 10, pt.y + bobY + chartFloatY));
        const alpha = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(sec * 3.2 + p.phase));

        ctx.globalAlpha = alpha;
        ctx.fillStyle = p.useAlt ? neonSecondary : neonPrimary;
        ctx.beginPath();
        ctx.arc(px, py, p.size, 0, Math.PI * 2);
        ctx.fill();
      }

      // Active traveling neon beacon gliding along the live balance trajectory
      const headProg = (sec * 0.22) % 1;
      const head = sampleCurve(headProg);
      const hy = Math.max(10, Math.min(H_LOGICAL - 10, head.y + chartFloatY));

      ctx.globalAlpha = 0.38;
      ctx.fillStyle = neonPrimary;
      ctx.beginPath();
      ctx.arc(head.x, hy, 6.2, 0, Math.PI * 2);
      ctx.fill();

      ctx.globalAlpha = 0.95;
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(head.x, hy, 2.3, 0, Math.PI * 2);
      ctx.fill();

      ctx.globalAlpha = 1;
      if (!reduced) fxState.rafId = requestAnimationFrame(drawFrame);
    }

    if (!reduced && !document.hidden && state.page === 'wallet') {
      fxState.rafId = requestAnimationFrame(drawFrame);
    }
  }

  function renderWalletChart(totalCents, transactions) {
    const svg = $('#walletHistorySvg');
    const deltaEl = $('#walletChartDelta');
    const minEl = $('#walletChartMin');
    const maxEl = $('#walletChartMax');
    const rangeEl = $('#walletChartRange');
    if (!svg) return;

    const latest = (transactions || []).slice(-10);
    if (rangeEl) rangeEl.textContent = latest.length ? `${latest.length} ${t('last10Steps')}` : t('last10Steps');

    // Walk backward from current balance across up to 10 settled steps.
    let cursor = totalCents;
    const pointsCents = [cursor];
    for (let i = latest.length - 1; i >= 0; i--) {
      const meta = txMeta(latest[i]);
      cursor -= meta.delta;
      pointsCents.unshift(cursor < 0n ? 0n : cursor);
    }
    if (pointsCents.length === 1) pointsCents.unshift(pointsCents[0]);

    const vals = pointsCents.map(c => Number(c) / 100);
    const minVal = Math.min(...vals);
    const maxVal = Math.max(...vals);
    const span = Math.max(0.01, maxVal - minVal);
    const first = vals[0];
    const last = vals[vals.length - 1];
    const diff = last - first;

    if (minEl) minEl.textContent = `Min ${fmt(minVal.toFixed(2))}`;
    if (maxEl) maxEl.textContent = `Peak ${fmt(maxVal.toFixed(2))}`;
    if (deltaEl) {
      deltaEl.className = `chart-delta-pill ${diff > 0.005 ? 'up' : (diff < -0.005 ? 'down' : '')}`;
      deltaEl.textContent = `${diff > 0.005 ? '+' : ''}${fmt(diff.toFixed(2))} NOVA`;
    }

    const W = 320, H = 112, padX = 10, padTop = 16, padBot = 16;
    const coords = vals.map((v, i) => {
      const x = padX + (i / Math.max(1, vals.length - 1)) * (W - padX * 2);
      const norm = span <= 0.011 ? 0.5 : (v - minVal) / span;
      const y = H - padBot - norm * (H - padTop - padBot);
      return {x, y};
    });

    // Smooth Catmull-Rom / cubic Bezier curve + collect exact segments for Neon Particle Tracer
    let d = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
    const segments = [];
    for (let i = 0; i < coords.length - 1; i++) {
      const p0 = coords[i === 0 ? i : i - 1];
      const p1 = coords[i];
      const p2 = coords[i + 1];
      const p3 = coords[i + 2 < coords.length ? i + 2 : i + 1];
      const cp1x = p1.x + (p2.x - p0.x) / 6;
      const cp1y = p1.y + (p2.y - p0.y) / 6;
      const cp2x = p2.x - (p3.x - p1.x) / 6;
      const cp2y = p2.y - (p3.y - p1.y) / 6;
      segments.push({x0: p1.x, y0: p1.y, cp1x, cp1y, cp2x, cp2y, x1: p2.x, y1: p2.y});
      d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
    }
    const lastPt = coords[coords.length - 1];
    const firstPt = coords[0];
    const areaD = `${d} L ${lastPt.x.toFixed(1)} ${H} L ${firstPt.x.toFixed(1)} ${H} Z`;
    const isNegative = diff < -0.005;
    const pal = PALETTES[document.body.dataset.palette] || PALETTES.violet;
    const strokeVar = isNegative ? 'var(--danger)' : 'var(--cyan)';
    const altGlow = isNegative ? '#ff8293' : pal.colors[0];

    svg.innerHTML = `
      <defs>
        <linearGradient id="walletChartArea" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${strokeVar}" stop-opacity="0.38"/>
          <stop offset="65%" stop-color="${altGlow}" stop-opacity="0.10"/>
          <stop offset="100%" stop-color="${strokeVar}" stop-opacity="0.01"/>
        </linearGradient>
        <linearGradient id="walletNeonStroke" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stop-color="${altGlow}"/>
          <stop offset="52%" stop-color="${strokeVar}"/>
          <stop offset="100%" stop-color="#ffffff"/>
        </linearGradient>
      </defs>
      <line x1="0" y1="${(H * 0.25).toFixed(1)}" x2="${W}" y2="${(H * 0.25).toFixed(1)}" stroke="currentColor" stroke-opacity="0.07" stroke-dasharray="3 4"/>
      <line x1="0" y1="${(H * 0.55).toFixed(1)}" x2="${W}" y2="${(H * 0.55).toFixed(1)}" stroke="currentColor" stroke-opacity="0.07" stroke-dasharray="3 4"/>
      <line x1="0" y1="${(H * 0.85).toFixed(1)}" x2="${W}" y2="${(H * 0.85).toFixed(1)}" stroke="currentColor" stroke-opacity="0.07" stroke-dasharray="3 4"/>
      <g class="wallet-chart-rise">
        <g class="wallet-chart-float">
          <path d="${areaD}" fill="url(#walletChartArea)" />
          <path d="${d}" fill="none" stroke="${strokeVar}" stroke-opacity="0.35" stroke-width="5.5" stroke-linecap="round" />
          <path class="wallet-neon-line" d="${d}" fill="none" stroke="url(#walletNeonStroke)" stroke-width="2.4" stroke-linecap="round" />
          ${coords.map((pt, idx) => `<circle cx="${pt.x.toFixed(1)}" cy="${pt.y.toFixed(1)}" r="${idx === coords.length - 1 ? 4.4 : 2.3}" fill="${idx === coords.length - 1 ? '#ffffff' : strokeVar}" stroke="${strokeVar}" stroke-width="1.6"/>`).join('')}
        </g>
      </g>`;

    startWalletChartParticles(coords, segments, isNegative);
  }

  async function loadWallet() {
    try {
      state.wallet = await api('/api/wallet');
      const avail = Number(state.wallet.balance || 0);
      const locked = Number(state.wallet.locked_balance || 0);
      const totalCents = cents(state.wallet.balance || 0) + cents(state.wallet.locked_balance || 0);
      animateNumber($('#walletBalance'), avail);
      animateNumber($('#homeBalance'), avail);
      renderWalletAddress();
      $('#walletLocked').textContent = `${fmt(locked)} NOVA`;
      animateNumber($('#walletTotalAssets'), Number(decimal(totalCents)), {suffix: ' NOVA'});
      const rows = state.wallet.recent_transactions || [];
      renderWalletChart(totalCents, rows);
      renderTransactions(rows);
    } catch (e) { toast(e.message, 'error'); }
  }

  function renderTransactions(rows) {
    $('#txCount').textContent = `${rows.length} / 10`;
    if (!rows.length) {
      $('#transactionList').className = 'transaction-list empty-state';
      $('#transactionList').innerHTML = `<div class="empty-orbit">✧</div><p>${esc(t('noTransactions'))}</p>`;
      return;
    }
    const ordered = rows.slice().reverse();
    $('#transactionList').className = 'transaction-list';
    $('#transactionList').innerHTML = ordered.map((r, i) => {
      const m = txMeta(r);
      const color = m.neutral ? 'var(--muted)' : (m.negative ? 'var(--danger)' : 'var(--green)');
      return `<button class="transaction-row" data-tx="${i}" data-action="transaction-detail">
        <span class="tx-icon">${m.negative ? '↗' : (m.neutral ? '•' : '✦')}</span>
        <span class="tx-copy"><strong>${esc(m.label)}</strong><small>${esc(m.sub)}</small></span>
        <span class="tx-amount" style="color:${color}">${m.sign}${m.absDisplay}<small>NOVA</small></span>
      </button>`;
    }).join('');
    $('#transactionList').dataset.rows = JSON.stringify(ordered);
  }

  function openTransactionDetails(row) {
    const m = txMeta(row);
    const details = [];
    if (row.at) details.push(['Time', new Date(row.at).toLocaleString()]);
    if (row.result) details.push(['Outcome', String(row.result).toUpperCase()]);
    if (row.stake != null) details.push(['Stake', `${fmt(row.stake)} NOVA`]);
    if (row.payout != null) details.push(['Payout', `${fmt(row.payout)} NOVA`]);
    if (row.multiplier != null) details.push(['Multiplier', `${Number(row.multiplier).toFixed(4)}×`]);
    if (row.fee != null) details.push(['Fee', `${fmt(row.fee)} NOVA`]);
    if (row.peer_id) details.push(['Peer ID', `ID ${row.peer_id}`]);
    if (row.character_id) details.push(['Card ID', `#${row.character_id}`]);
    if (row.mode) details.push(['Mode', String(row.mode).toUpperCase()]);
    if (row.risk) details.push(['Risk', String(row.risk).toUpperCase()]);
    if (row.score != null) details.push(['Score', `#${row.score}`]);
    if (row.id) details.push(['Reference', String(row.id)]);

    const color = m.neutral ? 'var(--muted)' : (m.negative ? 'var(--danger)' : 'var(--green)');
    openModal(m.label, `
      <div class="tx-detail-hero">
        <div>
          <strong style="color:${color}">${m.sign}${m.absDisplay} NOVA</strong>
          <span>${esc(m.sub)}</span>
        </div>
        <span class="tx-icon">${m.negative ? '↗' : (m.neutral ? '•' : '✦')}</span>
      </div>
      <div class="tx-detail-rows">
        ${details.map(([k, v]) => `<div class="tx-detail-row"><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`).join('')}
      </div>`, `<button class="outline-button" data-action="close-modal">${esc(t('close'))}</button>`);
  }

  /* ── Transfers ──────────────────────────────────────────────────────── */
  function openTransferModal(prefill = '') {
    const address = prefill || '';
    openModal(t('transferNova'), `<p class="modal-copy">Enter the destination Nova wallet and the amount. Your fee is calculated before confirmation.</p><label class="full-label">${esc(t('enterAddress'))}<input id="transferAddress" class="text-input" maxlength="32" placeholder="nova_…" value="${esc(address)}" /></label><label class="full-label" style="margin-top:10px">${esc(t('amount'))}<input id="transferAmount" class="text-input" type="number" inputmode="decimal" min="0.01" step="0.01" placeholder="0.00" /></label><label class="full-label" style="margin-top:10px">${esc(t('comment'))}<input id="transferComment" class="text-input" maxlength="180" placeholder="Optional note" /></label><div class="muted-note">Available: ${fmt(state.wallet.balance)} NOVA</div>`, `<button class="outline-button" data-action="close-modal">${esc(t('cancel'))}</button><button class="primary-button" id="transferContinue">${esc(t('continue'))} →</button>`);
    $('#transferContinue').addEventListener('click', async () => {
      const wallet_address = $('#transferAddress').value.trim();
      const amount = $('#transferAmount').value.trim();
      if (!/^nova_[1-9A-HJ-NP-Za-km-z]{27}$/.test(wallet_address)) { toast('Enter a valid Nova wallet address.', 'error'); return; }
      try {
        const q = await api('/api/transfer/quote', {method: 'POST', body: JSON.stringify({wallet_address, amount})});
        if (!q.sufficient) { toast(t('insufficient'), 'error'); return; }
        showTransferReview(q, $('#transferComment').value.trim());
      } catch (e) { toast(e.message, 'error'); }
    });
  }

  function showTransferReview(quote, comment) {
    const person = quote.recipient;
    showTransferReview.operationKey = uuid();
    const sliderId = 'transferSwipeConfirm';
    openModal(t('transferReview'), `<div class="quote-person"><img src="${esc(person.avatar_url)}" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src='${avatarFallback(person.name)}'"/><div><strong>${esc(person.name)}</strong><small>ID ${person.user_id} · ${esc(person.wallet_address)}</small></div></div><div class="quote-lines"><div class="quote-line"><span>${esc(t('amount'))}</span><strong>${fmt(quote.amount)} NOVA</strong></div><div class="quote-line"><span>${esc(t('fee'))}</span><strong>${fmt(quote.fee)} NOVA</strong></div><div class="quote-line total"><span>${esc(t('totalDebit'))}</span><strong>${fmt(quote.total_debit)} NOVA</strong></div></div>${comment ? `<p class="modal-copy" style="margin-top:10px">Note: ${esc(comment)}</p>` : ''}<p class="modal-copy">The amount and fee will be charged immediately after final confirmation. This action cannot be reversed.</p>`, `<button class="outline-button" data-action="open-transfer">${esc(t('back'))}</button>${swipeConfirmMarkup(sliderId, 'Swipe to transfer NOVA')}`);
    attachSwipeConfirm(sliderId, async () => {
      const transferKey = showTransferReview.operationKey;
      const result = await api('/api/transfer/confirm', {method: 'POST', body: JSON.stringify({wallet_address: person.wallet_address, amount: quote.amount, idempotency_key: transferKey, comment})});
      closeModal();
      toast(`Transfer sent · ${fmt(result.amount)} NOVA`);
      await loadWallet();
    });
  }

  /* ── Cards, Marketplace, Auctions & Market Stats ────────────────────── */
  function cardImage(cid) { return `/api/media/cards/${encodeURIComponent(cid)}?v=4`; }

  function normalizeNovaAmount(value) {
    let text = String(value ?? '').trim()
      .replace(/[۰-۹]/g, d => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
      .replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
      .replace(/[٫]/g, '.').replace(/[٬،]/g, ',')
      .replace(/\s*NOVA\s*$/i, '').trim();
    if (/^\d{1,3}(?:\s\d{3})+(?:[,.]\d+)?$/.test(text)) text = text.replace(/\s/g, '');
    if (text.includes('.') && text.includes(',')) {
      const decimalSep = text.lastIndexOf('.') > text.lastIndexOf(',') ? '.' : ',';
      const groupSep = decimalSep === '.' ? ',' : '.';
      const parts = text.split(decimalSep);
      if (parts.length !== 2 || !/^\d+$/.test(parts[1])) throw new Error('Enter a valid NOVA amount with up to 2 decimals.');
      const groups = parts[0].split(groupSep);
      if (groups.length < 2 || !/^\d{1,3}$/.test(groups[0]) || groups.slice(1).some(x => !/^\d{3}$/.test(x))) throw new Error('Enter a valid NOVA amount with up to 2 decimals.');
      text = groups.join('') + '.' + parts[1];
    } else if (text.includes(',')) {
      const groups = text.split(',');
      if (groups.length > 2 && /^\d{1,3}$/.test(groups[0]) && groups.slice(1).every(x => /^\d{3}$/.test(x))) {
        text = groups.join('');
      } else {
        const [whole, fraction, ...rest] = groups;
        if (rest.length || !/^\d+$/.test(whole) || !/^\d+$/.test(fraction || '')) throw new Error('Enter a valid NOVA amount with up to 2 decimals.');
        text = fraction.length > 0 && fraction.length <= 2 ? whole + '.' + fraction : (fraction.length === 3 && /^\d{1,3}$/.test(whole) ? whole + fraction : '');
      }
    } else if (/^\d{1,3}(?:\.\d{3})+$/.test(text)) {
      text = text.replace(/\./g, '');
    }
    if (!/^\d+(?:\.\d{1,2})?$/.test(text)) throw new Error('Enter a valid NOVA amount with up to 2 decimals.');
    const parsed = cents(text);
    if (parsed <= 0n) throw new Error('Amount must be greater than zero.');
    return decimal(parsed);
  }

  function countdownText(expiry) {
    const seconds = Math.max(0, Math.floor((new Date(expiry).getTime() - Date.now()) / 1000));
    const d = Math.floor(seconds / 86400), h = Math.floor((seconds % 86400) / 3600), m = Math.floor((seconds % 3600) / 60), s = seconds % 60;
    return [d, h, m, s].map(x => String(x).padStart(2, '0')).join(':');
  }

  function clubExpiryCountdownText(expiry) {
    const seconds = Math.max(0, Math.floor((new Date(expiry).getTime() - Date.now()) / 1000));
    const d = Math.floor(seconds / 86400);
    const h = Math.floor((seconds % 86400) / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = seconds % 60;
    const hms = [h, m, s].map(x => String(x).padStart(2, '0')).join(':');
    return state.lang === 'fa' ? `${d} روز و ${hms}` : `${d}d ${hms}`;
  }

  function startCountdownTicker() {
    if (state.countdownTimer) clearInterval(state.countdownTimer);
    state.countdownTimer = setInterval(() => {
      $$('[data-countdown]').forEach(el => {
        const next = countdownText(el.dataset.countdown);
        el.textContent = next;
        if (next === '00:00:00:00') el.classList.add('expired');
      });
      const wrap = $('#dailyTimerWrap');
      if (wrap && wrap.dataset.reset) {
        const ms = Math.max(0, new Date(wrap.dataset.reset).getTime() - Date.now());
        const h = Math.floor(ms / 3600000), m = Math.floor((ms % 3600000) / 60000), s = Math.floor((ms % 60000) / 1000);
        $('#dailyTimer').textContent = [h, m, s].map(x => String(x).padStart(2, '0')).join(':');
      }
      if (state.club?.active && state.club?.expires_at && $('#clubCountdownValue')) {
        $('#clubCountdownValue').textContent = clubExpiryCountdownText(state.club.expires_at);
      }
    }, 1000);
  }

  function cardTile(item, kind) {
    const card = item.card || item;
    const id = card.character_id;
    const title = card.name || `Card #${id}`;
    const price = kind === 'auction' ? (item.highest_bid && item.highest_bid !== '0.00' ? item.highest_bid : item.base_price) : item.price;
    const expiry = item.expires_at;
    const sellerLabel = item.seller_id ? `ID ${item.seller_id}` : '—';
    return `<article class="game-card"><div class="game-card-ribbon"><i></i><span>${kind === 'auction' ? 'LIVE AUCTION' : 'LIVE LISTING'}</span></div><img loading="lazy" class="game-card-image" src="${cardImage(id)}" alt="${esc(title)}" onerror="this.style.opacity='.18';this.style.objectFit='contain';this.src='${avatarFallback(title)}'"/><div class="game-card-body"><div class="game-card-name">${esc(title)}</div><div class="rarity-tag">${esc(card.rarity?.emoji || '✧')} ${esc(card.rarity?.name || '—')}</div><div class="game-card-meta"><span>#${id}</span><span class="seller-chip">${esc(sellerLabel)}</span></div><div class="game-card-meta"><strong data-countdown="${esc(expiry || '')}">${esc(expiry ? countdownText(expiry) : '—')}</strong><span>${kind === 'auction' ? '⌁ Bid' : 'NOVA'}</span></div><div class="game-card-price">${fmt(price)} <small>NOVA</small></div><button class="primary-button" data-action="${kind === 'auction' ? 'auction-details' : 'market-details'}" data-id="${esc(item.listing_id || item.auction_id)}">${esc(kind === 'auction' ? t('bid') : t('buy'))} ↗</button></div></article>`;
  }

  function rarityLabelFor(rarityId) {
    if (!rarityId) return t('allRarities');
    const found = state.rarities.find(r => String(r.rarity_id) === String(rarityId));
    return found ? `${found.emoji || '✧'} ${found.name}` : t('allRarities');
  }

  function sortOptionsFor(kind) {
    return [
      {value: 'newest', label: t('newest')},
      {value: 'oldest', label: t('oldest')},
      {value: 'price_low', label: kind === 'auction' ? t('bidLow') : t('priceLow')},
      {value: 'price_high', label: kind === 'auction' ? t('bidHigh') : t('priceHigh')},
    ];
  }

  function syncFilterTriggerLabels() {
    if ($('#marketRarityLabel')) $('#marketRarityLabel').textContent = rarityLabelFor(state.market.rarity);
    if ($('#marketSortLabel')) $('#marketSortLabel').textContent = sortOptionsFor('market').find(o => o.value === state.market.sort)?.label || t('newest');
    if ($('#auctionRarityLabel')) $('#auctionRarityLabel').textContent = rarityLabelFor(state.auction.rarity);
    if ($('#auctionSortLabel')) $('#auctionSortLabel').textContent = sortOptionsFor('auction').find(o => o.value === state.auction.sort)?.label || t('newest');
  }

  function rarityPickerOptions(allowed) {
    const rows = allowed?.length ? state.rarities.filter(r => allowed.includes(Number(r.rarity_id))) : state.rarities;
    return [
      {value: '', label: t('allRarities'), sub: state.lang === 'fa' ? 'نمایش همه کارت‌ها' : 'Show all allowed rarities'},
      ...rows.map(r => ({value: String(r.rarity_id), label: `${r.emoji || '✧'} ${r.name}`, sub: `Rarity ID ${r.rarity_id}`})),
    ];
  }

  function resetMarketplace() {
    state.market.page = 0;
    state.market.hasMore = true;
    state.market.query = $('#marketSearch').value;
    syncFilterTriggerLabels();
    $('#marketGrid').innerHTML = '';
    loadMarketplace();
    observeSentinel('marketSentinel', 'market');
  }

  async function loadMarketplace() {
    if (state.market.loading || !state.market.hasMore) return;
    state.market.loading = true;
    $('#marketLoading').classList.remove('hidden');
    try {
      const q = new URLSearchParams({page: state.market.page, q: state.market.query, sort: state.market.sort});
      if (state.market.rarity) q.set('rarity_id', state.market.rarity);
      const data = await api(`/api/marketplace?${q}`);
      $('#marketTotalCount').textContent = Number(data.total || 0).toLocaleString();
      $('#marketGrid').insertAdjacentHTML('beforeend', data.items.map(x => cardTile(x, 'market')).join(''));
      state.market.hasMore = data.has_more;
      state.market.page++;
      if (!data.items.length && state.market.page === 1) $('#marketGrid').innerHTML = `<div class="empty-state" style="grid-column:1/-1"><p>${esc(t('noListings'))}</p></div>`;
    } catch (e) { toast(e.message, 'error'); }
    finally { state.market.loading = false; $('#marketLoading').classList.add('hidden'); }
  }

  function observeSentinel(id, kind) {
    state.observer?.disconnect();
    const el = $(`#${id}`);
    if (!el || !('IntersectionObserver' in window)) return;
    state.observer = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting)) kind === 'market' ? loadMarketplace() : loadAuctions();
    }, {rootMargin: '450px'});
    state.observer.observe(el);
  }

  let marketSearchTimer;
  function bindMarketFilters() {
    $('#marketSearch').addEventListener('input', () => { clearTimeout(marketSearchTimer); marketSearchTimer = setTimeout(resetMarketplace, 350); });
    $('#auctionSearch').addEventListener('input', () => { clearTimeout(marketSearchTimer); marketSearchTimer = setTimeout(resetAuctions, 350); });
  }

  function renderMarketIntelHtml(stats) {
    const s = stats || {};
    const mktCount = Number(s.market_active_count ?? s.other_market_count ?? s.marketplace?.active_count ?? 0);
    const mktLowest = s.market_lowest_price ?? s.other_market_lowest ?? s.marketplace?.lowest ?? null;
    const mktAvg = s.market_average_price ?? s.other_market_average ?? s.marketplace?.average ?? null;
    const aucCount = Number(s.auction_active_count ?? s.other_auction_count ?? s.auction?.active_count ?? 0);
    const aucLowest = s.auction_lowest_price ?? s.other_auction_lowest ?? s.auction?.lowest ?? null;
    return `
      <div class="market-intel-box">
        <div class="market-intel-head">
          <span>✦ ${esc(t('marketIntel'))}</span>
          <small>${esc(t('activeCompeting'))}: <b>${mktCount}</b></small>
        </div>
        <div class="market-intel-grid">
          <div><small>${esc(t('lowestMarket'))}</small><strong>${mktLowest != null ? `${fmt(mktLowest)} NOVA` : '—'}</strong></div>
          <div><small>${esc(t('avgMarket'))}</small><strong>${mktAvg != null ? `${fmt(mktAvg)} NOVA` : '—'}</strong></div>
          <div><small>${esc(t('lowestAuction'))}</small><strong>${aucLowest != null ? `${fmt(aucLowest)} NOVA` : '—'}</strong></div>
          <div><small>${esc(t('activeAuctions'))}</small><strong>${aucCount}</strong></div>
        </div>
      </div>`;
  }

  async function openMarketDetails(id) {
    const item = await api(`/api/marketplace/item/${encodeURIComponent(id)}`);
    if (!item) { toast(t('noListings'), 'error'); return; }
    const c = item.card;
    const range = c.price_range || {};
    const fee = feeCalc(item.price, state.settings.marketplace_fee_percent || 0, state.settings.marketplace_fee_cap || 0);
    openModal(t('viewDetails'), `
      <div class="detail-card-hero">
        <img src="${cardImage(c.character_id)}" onerror="this.src='${avatarFallback(c.name)}'"/>
        <div><h3>${esc(c.name)}</h3><p>${esc(c.rarity?.emoji || '✧')} ${esc(c.rarity?.name || '—')}</p><p>Seller ID: <b>${item.seller_id}</b></p><p>Card ID: <b>#${c.character_id}</b></p></div>
      </div>
      <div class="detail-grid">
        <div><small>${esc(t('totalGathers'))}</small><strong>${Number(c.total_gathers || 0).toLocaleString()}</strong></div>
        <div><small>${esc(t('price'))}</small><strong>${fmt(item.price)} NOVA</strong></div>
        <div><small>${esc(t('minimum'))}</small><strong>${fmt(range.min || 0)} NOVA</strong></div>
        <div><small>${esc(t('maximum'))}</small><strong>${range.max == null ? '—' : fmt(range.max) + ' NOVA'}</strong></div>
      </div>
      ${renderMarketIntelHtml(item.market_stats)}
      <div class="quote-lines">
        <div class="quote-line"><span>${esc(t('fee'))} (seller)</span><strong>${fmt(fee)} NOVA</strong></div>
        <div class="quote-line total"><span>${esc(t('net'))}</span><strong>${fmt(decimal(cents(item.price) - cents(fee)))} NOVA</strong></div>
      </div>`, `<button class="outline-button" data-action="close-modal">${esc(t('cancel'))}</button><button class="primary-button" id="confirmMarketBuy">${esc(t('buyConfirm'))}</button>`);
    const purchaseKey = uuid();
    $('#confirmMarketBuy').addEventListener('click', () => confirmModal(t('buyConfirm'), `Buy ${c.name} (#${c.character_id}) for ${fmt(item.price)} NOVA? The seller fee is deducted from the seller's proceeds.`, async () => {
      await api('/api/marketplace/buy', {method: 'POST', body: JSON.stringify({listing_id: id, idempotency_key: purchaseKey})});
      closeModal();
      toast('Card purchased successfully');
      await loadWallet();
      resetMarketplace();
    }, t('confirm')));
  }

  async function openHaremPicker(kind) {
    const allowedRarities = kind === 'market' ? state.marketplaceAllowedRarities : state.auctionAllowedRarities;
    let page = 0, has = true, loading = false, query = '', rarity = '';
    const renderPickerContent = () => {
      openModal(t('chooseCard'), `
        <div class="market-toolbar" style="grid-template-columns:1fr 1fr">
          <label class="search-field"><span>⌕</span><input id="haremSearch" placeholder="Search your cards" value="${esc(query)}" /></label>
          <button type="button" id="haremRarityBtn" class="picker-trigger"><span id="haremRarityLabel">${esc(rarityLabelFor(rarity))}</span><i>▾</i></button>
        </div>
        <div id="haremGrid" class="card-grid"></div>
        <div id="haremSentinel" class="load-sentinel"></div>
        <div id="haremLoading" class="loading-line">${esc(t('loading'))}</div>`, `<button class="outline-button" data-action="close-modal">${esc(t('cancel'))}</button>`);
    };

    const mountPickerEvents = async () => {
      const fetchCards = async (reset = false) => {
        if (loading || !has) return;
        loading = true;
        $('#haremLoading')?.classList.remove('hidden');
        try {
          const params = new URLSearchParams({page: String(page), q: query, kind});
          if (rarity) params.set('rarity_id', rarity);
          const data = await api(`/api/harem?${params}`);
          $('#haremGrid')?.insertAdjacentHTML('beforeend', data.items.map(c => `<button class="game-card" data-action="choose-harem-card" data-id="${c.character_id}" data-kind="${kind}"><img class="game-card-image" loading="lazy" src="${cardImage(c.character_id)}"/><div class="game-card-body"><div class="game-card-name">${esc(c.name)}</div><div class="rarity-tag">${esc(c.rarity?.emoji || '✧')} ${esc(c.rarity?.name || '—')}</div><div class="game-card-meta">#${c.character_id} · ×${c.owned_count}</div></div></button>`).join(''));
          has = data.has_more;
          page++;
          if (reset && !data.items.length && $('#haremGrid')) $('#haremGrid').innerHTML = `<div class="empty-state" style="grid-column:1/-1"><p>${esc(t('noCards'))}</p></div>`;
        } catch (e) { toast(e.message, 'error'); }
        finally { loading = false; $('#haremLoading')?.classList.add('hidden'); }
      };
      const reset = () => { page = 0; has = true; if ($('#haremGrid')) $('#haremGrid').innerHTML = ''; fetchCards(true); };
      await fetchCards(true);
      if ('IntersectionObserver' in window && $('#haremSentinel')) {
        const sentinel = $('#haremSentinel');
        const modalBody = $('.modal-body');
        const pickerObserver = new IntersectionObserver(entries => { if (entries.some(e => e.isIntersecting)) fetchCards(false); }, {root: modalBody, rootMargin: '180px'});
        pickerObserver.observe(sentinel);
        $('#modalRoot').querySelector('[data-action="close-modal"]')?.addEventListener('click', () => pickerObserver.disconnect(), {once: true});
      }
      let timer;
      $('#haremSearch')?.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { query = $('#haremSearch').value.trim(); reset(); }, 250); });
      $('#haremRarityBtn')?.addEventListener('click', () => {
        openPickerModal({
          title: t('rarity'),
          options: rarityPickerOptions(allowedRarities),
          value: rarity,
          onSelect: async (val) => {
            rarity = val;
            page = 0; has = true; loading = false;
            renderPickerContent();
            await mountPickerEvents();
          },
        });
      });
    };

    renderPickerContent();
    await mountPickerEvents();
  }

  function openListForm(card, kind) {
    closeModal();
    const range = card.price_range || {};
    const label = kind === 'auction' ? t('basePrice') : t('price');
    const createKey = uuid();
    openModal(kind === 'auction' ? t('createAuction') : t('createListing'), `
      <div class="detail-card-hero">
        <img src="${cardImage(card.character_id)}"/>
        <div>
          <h3>${esc(card.name)}</h3>
          <p>#${card.character_id} · ${esc(card.rarity?.name || '—')}</p>
          <p>${esc(t('totalGathers'))}: <b>${Number(card.total_gathers || 0).toLocaleString()}</b></p>
          <p>Floor: <b>${fmt(range.min || 0)} NOVA</b>${range.max != null ? ` · Max: <b>${fmt(range.max)} NOVA</b>` : ''}</p>
        </div>
      </div>
      <div id="listMarketIntel"><div class="loading-line">${esc(t('loading'))}</div></div>
      <label class="full-label" style="margin-top:14px">${esc(label)} (NOVA)<input id="newListingPrice" class="text-input" type="text" inputmode="decimal" autocomplete="off" placeholder="0.00" /></label>
      <div id="listingEstimate" class="modal-copy" style="margin-top:9px"></div>`, `<button class="outline-button" data-action="close-modal">${esc(t('cancel'))}</button><button class="primary-button" id="listingContinue">${esc(t('continue'))}</button>`);

    api(`/api/cards/${Number(card.character_id)}/market-stats`).then(res => {
      const box = $('#listMarketIntel');
      if (box) box.innerHTML = renderMarketIntelHtml(res.market_stats);
    }).catch(() => {
      const box = $('#listMarketIntel');
      if (box) box.innerHTML = '';
    });

    $('#newListingPrice').addEventListener('input', () => {
      const price = $('#newListingPrice').value;
      if (!price) { $('#listingEstimate').textContent = ''; return; }
      try {
        const normalized = normalizeNovaAmount(price);
        const percent = kind === 'auction' ? state.settings.auction_fee_percent : state.settings.marketplace_fee_percent;
        const cap = kind === 'auction' ? state.settings.auction_fee_cap : state.settings.marketplace_fee_cap;
        const fee = feeCalc(normalized, percent || 0, cap || 0);
        $('#listingEstimate').textContent = `${t('fee')}: ${fmt(fee)} NOVA · ${t('net')}: ${fmt(decimal(cents(normalized) - cents(fee)))} NOVA`;
      } catch { $('#listingEstimate').textContent = 'Enter a valid amount (up to 2 decimals).'; }
    });

    $('#listingContinue').addEventListener('click', () => {
      try {
        const price = normalizeNovaAmount($('#newListingPrice').value);
        $('#newListingPrice').value = price;
        if (cents(price) < cents(range.min || 0)) throw new Error(`Minimum is ${fmt(range.min || 0)} NOVA`);
        confirmModal(kind === 'auction' ? t('auctionConfirm') : t('listConfirm'), `${card.name} (#${card.character_id}) · ${label}: ${fmt(price)} NOVA. ${kind === 'auction' ? 'The auction will run for 24 hours.' : 'The listing will remain active for 3 days.'}`, async () => {
          await api(kind === 'auction' ? '/api/auctions' : '/api/marketplace/listings', {
            method: 'POST',
            body: JSON.stringify(kind === 'auction' ? {character_id: card.character_id, base_price: price, idempotency_key: createKey} : {character_id: card.character_id, price, idempotency_key: createKey}),
          });
          closeModal();
          toast('Your card is now listed');
          kind === 'auction' ? resetAuctions() : resetMarketplace();
        }, t('confirm'));
      } catch (e) { toast(e.message, 'error'); }
    });
  }

  async function openMyListings(kind) {
    const route = kind === 'auction' ? '/api/auctions/mine' : '/api/marketplace/mine';
    const rows = await api(route);
    openModal(kind === 'auction' ? t('myAuctions') : t('myListings'), rows.length ? rows.map(x => `<div class="transaction-row" style="cursor:default;margin-bottom:8px"><img src="${cardImage(x.character_id)}" style="width:43px;height:52px;object-fit:cover;border-radius:10px"/><span class="tx-copy"><strong>${esc(x.card.name)}</strong><small>#${x.character_id} · ${fmt(kind === 'auction' ? x.highest_bid || x.base_price : x.price)} NOVA</small><small data-countdown="${esc(x.expires_at)}">${countdownText(x.expires_at)}</small></span><button class="danger-button small-button" data-action="cancel-owned" data-kind="${kind}" data-id="${esc(x.listing_id || x.auction_id)}">Cancel</button></div>`).join('') : `<div class="empty-state"><p>${esc(kind === 'auction' ? t('noAuctions') : t('noListings'))}</p></div>`);
  }

  async function cancelOwned(kind, id) {
    confirmModal(kind === 'auction' ? t('cancelAuction') : t('cancelListing'), 'The card will be returned to your harem. Any current auction bid will be unlocked and returned to the bidder.', async () => {
      await api(kind === 'auction' ? '/api/auctions/cancel' : '/api/marketplace/cancel', {method: 'POST', body: JSON.stringify(kind === 'auction' ? {auction_id: id} : {listing_id: id, idempotency_key: uuid()})});
      closeModal();
      toast('Listing cancelled');
      kind === 'auction' ? resetAuctions() : resetMarketplace();
    }, t('cancel'), true);
  }

  function resetAuctions() {
    state.auction.page = 0;
    state.auction.hasMore = true;
    state.auction.query = $('#auctionSearch').value;
    syncFilterTriggerLabels();
    $('#auctionGrid').innerHTML = '';
    loadAuctions();
    observeSentinel('auctionSentinel', 'auction');
  }

  async function loadAuctions() {
    if (state.auction.loading || !state.auction.hasMore) return;
    state.auction.loading = true;
    $('#auctionLoading').classList.remove('hidden');
    try {
      const q = new URLSearchParams({page: state.auction.page, q: state.auction.query, sort: state.auction.sort});
      if (state.auction.rarity) q.set('rarity_id', state.auction.rarity);
      const data = await api(`/api/auctions?${q}`);
      $('#auctionTotalCount').textContent = Number(data.total || 0).toLocaleString();
      $('#auctionGrid').insertAdjacentHTML('beforeend', data.items.map(x => cardTile(x, 'auction')).join(''));
      state.auction.hasMore = data.has_more;
      state.auction.page++;
      if (!data.items.length && state.auction.page === 1) $('#auctionGrid').innerHTML = `<div class="empty-state" style="grid-column:1/-1"><p>${esc(t('noAuctions'))}</p></div>`;
    } catch (e) { toast(e.message, 'error'); }
    finally { state.auction.loading = false; $('#auctionLoading').classList.add('hidden'); }
  }

  async function openAuctionDetails(id) {
    const item = await api(`/api/auctions/item/${encodeURIComponent(id)}`);
    if (!item) { toast(t('noAuctions'), 'error'); return; }
    const c = item.card;
    const high = item.minimum_next_bid || item.base_price;
    openModal(t('viewDetails'), `
      <div class="detail-card-hero">
        <img src="${cardImage(c.character_id)}"/>
        <div><h3>${esc(c.name)}</h3><p>${esc(c.rarity?.emoji || '✧')} ${esc(c.rarity?.name || '—')}</p><p>Seller ID: <b>${item.seller_id}</b></p><p>Card ID: <b>#${c.character_id}</b></p></div>
      </div>
      <div class="detail-grid">
        <div><small>${esc(t('totalGathers'))}</small><strong>${Number(c.total_gathers || 0).toLocaleString()}</strong></div>
        <div><small>${esc(t('startingPrice'))}</small><strong>${fmt(item.base_price)} NOVA</strong></div>
        <div><small>${esc(t('currentBid'))}</small><strong>${fmt(item.highest_bid)} NOVA</strong></div>
        <div><small>${esc(t('expiresIn'))}</small><strong>${countdownText(item.expires_at)}</strong></div>
      </div>
      ${renderMarketIntelHtml(item.market_stats)}
      <p class="modal-copy" style="margin-top:12px">${esc(t('bidLock'))}</p>
      <label class="full-label">${esc(t('nextBid'))}<input class="text-input" id="bidAmount" type="number" min="${Number(high)}" step="0.01" value="${Number(high)}" /></label>`, `<button class="outline-button" data-action="close-modal">${esc(t('cancel'))}</button><button class="primary-button" id="bidContinue">${esc(t('continue'))}</button>`);
    const bidKey = uuid();
    $('#bidContinue').addEventListener('click', () => {
      const bid = $('#bidAmount').value;
      try {
        if (cents(bid) < cents(high)) throw new Error(`Minimum next bid is ${fmt(high)} NOVA`);
        confirmModal(t('bidConfirm'), `Your bid: ${fmt(bid)} NOVA. This amount will be locked until you are outbid or the auction ends.`, async () => {
          await api('/api/auctions/bid', {method: 'POST', body: JSON.stringify({auction_id: id, amount: bid, idempotency_key: bidKey})});
          closeModal();
          toast('Your bid was accepted');
          await loadWallet();
          resetAuctions();
        }, t('confirm'));
      } catch (e) { toast(e.message, 'error'); }
    });
  }

  /* ── Daily Reward & AirDrops ────────────────────────────────────────── */
  async function loadDaily() {
    try {
      state.daily = await api('/api/daily-reward');
      $('#dailyRemaining').textContent = `${state.daily.remaining_claims} / ${state.daily.limit}`;
      $('#dailyRange').textContent = `${fmt(state.daily.reward_min)}–${fmt(state.daily.reward_max)} NOVA`;
      const exhausted = state.daily.remaining_claims <= 0;
      $('#claimDailyButton').disabled = exhausted;
      $('#claimDailyButton').innerHTML = exhausted ? `<span>◷</span><span>${esc(t('dailyWait'))}</span>` : `<span>✧</span><span>${esc(t('claimReward'))}</span>`;
      $('#dailyTimerWrap').classList.toggle('hidden', !exhausted);
      if (exhausted) {
        $('#dailyTimerWrap').dataset.reset = state.daily.reset_at;
        startCountdownTicker();
      } else {
        $('#dailyMessage').textContent = '';
      }
    } catch (e) { toast(e.message, 'error'); }
  }

  async function claimDaily() {
    const btn = $('#claimDailyButton');
    const stage = $('#dailyBurstStage');
    const winOverlay = $('#dailyWinOverlay');
    const winAmount = $('#dailyWinAmount');
    if (btn.disabled) return;
    btn.disabled = true;
    $('#dailyMessage').textContent = t('processing');
    winOverlay?.classList.add('hidden');
    stage?.classList.remove('bursting');
    stage?.classList.add('charging');
    playSfx('tap');
    try {
      state.dailyClaimKey ||= uuid();
      const started = performance.now();
      const result = await api('/api/daily-reward/claim', {method: 'POST', body: JSON.stringify({idempotency_key: state.dailyClaimKey})});
      state.dailyClaimKey = null;
      const elapsed = performance.now() - started;
      await new Promise(resolve => setTimeout(resolve, Math.max(0, 1250 - elapsed)));

      stage?.classList.remove('charging');
      if (result.claimed) {
        void stage?.offsetWidth;
        stage?.classList.add('bursting');
        if (winAmount) winAmount.textContent = `+${fmt(result.reward)} NOVA`;
        winOverlay?.classList.remove('hidden');
        try { navigator.vibrate?.([14, 40, 22]); } catch (_) {}
        playSfx('daily');
        state.space3D?.pulse?.(1.1);
        $('#dailyMessage').textContent = `✦ +${fmt(result.reward)} NOVA`;
        toast(`You received ${fmt(result.reward)} NOVA`);
        await new Promise(resolve => setTimeout(resolve, 900));
        await loadWallet();
      } else {
        $('#dailyMessage').textContent = t('dailyWait');
      }
      await loadDaily();
    } catch (e) {
      stage?.classList.remove('charging', 'bursting');
      winOverlay?.classList.add('hidden');
      $('#dailyMessage').textContent = '';
      toast(e.message, 'error');
      btn.disabled = false;
    }
  }

  async function redeemAirdrop() {
    const code = $('#airdropCode').value.trim().toUpperCase();
    if (!code) { toast('Enter a gift code', 'error'); return; }
    $('#airdropMessage').textContent = t('processing');
    try {
      const result = await api('/api/airdrops/redeem', {method: 'POST', body: JSON.stringify({code})});
      $('.airdrop-art').classList.remove('revealed');
      void $('.airdrop-art').offsetWidth;
      $('.airdrop-art').classList.add('revealed');
      $('#airdropMessage').textContent = `✦ +${fmt(result.reward)} NOVA`;
      $('#airdropCode').value = '';
      playSfx('daily');
      state.space3D?.pulse?.(1.0);
      toast(`Gift received · ${fmt(result.reward)} NOVA`);
      await loadWallet();
    } catch (e) { $('#airdropMessage').textContent = ''; toast(e.message, 'error'); }
  }

  function openUpdatesChannel() {
    const url = state.settings?.updates_channel_url || 'https://t.me/Character_Gather_News';
    if (tg?.openTelegramLink && /^https?:\/\/t\.me\//i.test(url)) {
      tg.openTelegramLink(url);
      return;
    }
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.target = '_blank';
    anchor.rel = 'noopener noreferrer';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  }

  /* ── Leaderboard Top 3 Podium + Ranks 4–20 ──────────────────────────── */
  async function loadLeaderboard(kind) {
    $$('.segmented-tabs button').forEach(b => b.classList.toggle('active', b.dataset.board === kind));
    $('#leaderboardPodium')?.classList.add('hidden');
    $('#leaderboardList').innerHTML = `<div class="loading-line">${esc(t('loading'))}</div>`;
    try {
      const data = await api(`/api/leaderboard?kind=${kind}`);
      const items = data.items || [];
      const formatVal = (val) => kind === 'cards' ? `${Number(val).toLocaleString()} cards` : `${fmt(val)} NOVA`;
      const unitLabel = kind === 'wealth' ? 'Total assets' : kind === 'cards' ? 'Cards owned' : 'Transferred today';

      const podiumEl = $('#leaderboardPodium');
      if (podiumEl && items.length >= 3) {
        const top3 = [
          {rank: 2, row: items[1], cls: 'podium-2', crown: '♛'},
          {rank: 1, row: items[0], cls: 'podium-1', crown: '♔'},
          {rank: 3, row: items[2], cls: 'podium-3', crown: '♜'},
        ];
        podiumEl.innerHTML = top3.map(({rank, row, cls, crown}) => `
          <article class="podium-card ${cls}">
            <span class="podium-crown">${crown}</span>
            <span class="podium-rank">#${rank}</span>
            <strong class="podium-name">${esc(row.name)}</strong>
            <span class="podium-id">ID ${esc(row.user_id)}</span>
            <span class="podium-score">${esc(formatVal(row.value))}</span>
          </article>`).join('');
        podiumEl.classList.remove('hidden');
        const rest = items.slice(3);
        $('#leaderboardList').innerHTML = rest.map((x, idx) => `
          <div class="leader-row">
            <span class="rank-num">${idx + 4}</span>
            <span class="rank-name"><strong>${esc(x.name)}</strong><small>ID ${x.user_id}</small></span>
            <span class="rank-value">${esc(formatVal(x.value))}<small>${esc(unitLabel)}</small></span>
          </div>`).join('');
      } else {
        if (podiumEl) podiumEl.classList.add('hidden');
        $('#leaderboardList').innerHTML = items.length ? items.map((x, i) => `
          <div class="leader-row">
            <span class="rank-num ${i === 0 ? 'top-1' : ''}">${i + 1}</span>
            <span class="rank-name"><strong>${esc(x.name)}</strong><small>ID ${x.user_id}</small></span>
            <span class="rank-value">${esc(formatVal(x.value))}<small>${esc(unitLabel)}</small></span>
          </div>`).join('') : `<div class="empty-state"><p>${esc(t('noResults'))}</p></div>`;
      }
      $('#leaderboardUpdated').textContent = `${t('updated')} ${new Date(data.updated_at).toLocaleString()}${data.cached ? ' · Cached' : ''}`;
    } catch (e) { $('#leaderboardList').innerHTML = ''; toast(e.message, 'error'); }
  }

  /* ── LootBox Player View ────────────────────────────────────────────── */
  function renderLootboxPrizes(prizes) {
    const all = prizes || [];
    const visible = state.lootboxExpanded ? all : all.slice(0, 4);
    $('#lootboxPrizeList').innerHTML = visible.map(prize => `
      <div class="lootbox-prize-line"><span class="prize-star">✧</span><span class="prize-description"><strong>${esc(prize.name)}</strong><small>${esc(prize.description)}</small></span><span class="prize-tag">REWARD</span></div>
    `).join('') || '<div class="empty-state"><p>The prize table has not been configured yet.</p></div>';
    const toggle = $('#lootboxPrizeToggle');
    toggle.classList.toggle('hidden', all.length <= 4);
    toggle.textContent = state.lootboxExpanded ? 'Show fewer rewards' : `Show all ${all.length} rewards`;
  }

  async function loadLootbox() {
    try {
      const info = await api('/api/lootbox');
      state.lootboxInfo = info;
      const boxes = info.boxes || [];
      if (!boxes.some(box => box.id === state.lootboxBoxId)) state.lootboxBoxId = boxes[0]?.id || null;
      const selected = boxes.find(box => box.id === state.lootboxBoxId) || null;
      $('#lootboxBoxes').innerHTML = boxes.map(box => `
        <button class="lootbox-choice ${box.id === state.lootboxBoxId ? 'selected' : ''}" data-action="select-lootbox" data-box-id="${esc(box.id)}" style="--box-theme:${/^#[0-9a-f]{6}$/i.test(box.theme_color || '') ? box.theme_color : '#8c7dff'}">
          <span class="lootbox-choice-icon">❖</span><span><strong>${esc(box.name)}</strong><small>${fmt(box.price)} NOVA · ${Number(box.inventory || 0)} free${box.preset && box.preset !== 'custom' ? ` · ${esc(String(box.preset).toUpperCase())}` : ''}</small></span><b>↗</b>
        </button>`).join('') || '<div class="empty-state">No LootBoxes are available yet.</div>';
      $('#lootboxPriceLabel').textContent = selected ? `${fmt(selected.price)} NOVA` : '— NOVA';
      $('#lootboxFreeCount').textContent = `${selected?.free_opens || 0}${selected?.inventory ? ` + ${selected.inventory}` : ''}`;
      $('#lootboxDisabled').classList.toggle('hidden', !!selected);
      $('#lootboxOpenButton').disabled = !selected || state.lootboxOpening;
      $('#lootboxOpenButton').textContent = ((selected?.free_opens || 0) > 0 || selected?.inventory > 0) ? '✦ Open free LootBox' : `✦ Open ${selected ? selected.name : 'LootBox'} for ${fmt(selected?.price || 0)} NOVA`;
      if (selected) {
        $('.lootbox-hero').style.setProperty('--lootbox-theme', selected.theme_color || '#8c7dff');
        $('.lootbox-hero-copy strong').textContent = `${selected.name} · one box, many possibilities`;
        renderLootboxPrizes(selected.prizes || []);
      } else renderLootboxPrizes([]);
    } catch (e) { toast(e.message, 'error'); }
  }

  function renderLootboxResult(result) {
    const cards = (result.cards || []).map(card => `
      <div class="lootbox-card-reward"><img src="${cardImage(card.character_id)}" alt="${esc(card.name)}" onerror="this.src='${avatarFallback(card.name)}'"/><span><strong>${esc(card.name)}</strong><small>${esc(card.rarity?.emoji || '✧')} ${esc(card.rarity?.name || 'Card')} · #${card.character_id}</small></span></div>
    `).join('');
    const nova = Number(result.nova_reward || 0) > 0 ? `<div class="lootbox-nova-reward">✦ +${fmt(result.nova_reward)} NOVA</div>` : '';
    $('#lootboxResult').innerHTML = `<div class="lootbox-result-spark">✦</div><div class="lootbox-result-title">${result.free ? 'FREE OPEN REWARD' : 'YOU UNLOCKED'}</div><h3>${esc(result.prize_name || 'Mystery reward')}</h3>${nova}${cards || '<p class="muted-note">Your reward has been added to your account.</p>'}`;
    $('#lootboxResult').classList.remove('hidden', 'revealed');
    void $('#lootboxResult').offsetWidth;
    $('#lootboxResult').classList.add('revealed');
  }

  async function openLootbox() {
    if (state.lootboxOpening) return;
    state.lootboxOpening = true;
    state.lootboxKey ||= uuid();
    $('#lootboxOpenButton').disabled = true;
    $('#lootboxResult').classList.add('hidden');
    const crate = $('#lootboxCrate');
    const hero = $('.lootbox-hero');
    crate.classList.remove('opening'); hero.classList.remove('opening');
    void crate.offsetWidth;
    crate.classList.add('opening'); hero.classList.add('opening');
    const animationStarted = performance.now();
    playSfx('open');
    try {
      const result = await api('/api/lootbox/open', {method: 'POST', body: JSON.stringify({idempotency_key: state.lootboxKey, box_id: state.lootboxBoxId})});
      const elapsed = performance.now() - animationStarted;
      await new Promise(resolve => setTimeout(resolve, Math.max(0, 1320 - elapsed)));
      playSfx('daily');
      state.space3D?.pulse?.(1.3);
      renderLootboxResult(result);
      state.lootboxKey = null;
      await loadWallet();
    } catch (e) {
      toast(e.message, 'error');
      if (/unavailable|insufficient|not configured|no configured prizes/i.test(e.message)) state.lootboxKey = null;
    } finally {
      state.lootboxOpening = false;
      crate.classList.remove('opening'); hero.classList.remove('opening');
      $('#lootboxOpenButton').disabled = !state.lootboxInfo?.enabled;
      await loadLootbox();
    }
  }

  /* ── Nova Club Luxury View ──────────────────────────────────────────── */
  async function loadClub() {
    try {
      const club = await api('/api/club');
      state.club = club;
      const isActive = Boolean(club.active);
      $('#clubStatus').textContent = isActive
        ? (state.lang === 'fa' ? 'عضویت فعال' : 'ACTIVE MEMBERSHIP')
        : (state.lang === 'fa' ? 'عضویت غیرفعال' : 'NOT A MEMBER');

      const countdownEl = $('#clubExpiryCountdown');
      if (countdownEl) {
        countdownEl.classList.toggle('hidden', !(isActive && club.expires_at));
        if (isActive && club.expires_at) $('#clubCountdownValue').textContent = clubExpiryCountdownText(club.expires_at);
      }

      if ($('#clubBuyEyebrow')) $('#clubBuyEyebrow').textContent = isActive ? 'RENEW & EXTEND' : 'MEMBERSHIP PASS';
      if ($('#clubBuyTitle')) $('#clubBuyTitle').textContent = isActive ? (state.lang === 'fa' ? 'تمدید اشتراک باشگاه' : 'Extend your pass') : (state.lang === 'fa' ? 'دریافت عضویت باشگاه نوا' : 'Get Nova Club');
      if ($('#clubPurchaseBtnLabel')) $('#clubPurchaseBtnLabel').textContent = isActive ? (state.lang === 'fa' ? 'تمدید / افزایش اعتبار' : 'Renew / Extend membership') : (state.lang === 'fa' ? 'فعال‌سازی عضویت' : 'Activate membership');

      animateNumber($('#clubCashbackBalance'), Number(club.cashback_balance || 0), {suffix: ' NOVA'});
      $('#clubCashbackInfo').textContent = `${club.cashback_percent}% of eligible net mini-game losses · min ${fmt(club.cashback_min_withdraw)} NOVA`;
      $('#clubCashbackWithdraw').disabled = !club.active || Number(club.cashback_balance) < Number(club.cashback_min_withdraw);
      $('#clubClaimReward').disabled = !club.active || !!club.login_claimed_today;
      $('#clubClaimReward').textContent = club.login_claimed_today ? 'Today claimed' : `Claim day ${club.login_day} reward`;

      const plans = club.plans || [];
      const startingPrice = plans.length ? Math.min(...plans.map(plan => Number(plan.price))) : 0;
      $('#clubStartingPrice').textContent = plans.length ? `${fmt(startingPrice)} NOVA` : 'No plans configured';
      if (!plans.some(plan => Number(plan.days) === Number(state.clubSelectedDays))) {
        state.clubSelectedDays = plans[0] ? Number(plans[0].days) : null;
      }
      updateClubCost();

      const rewards = club.login_rewards || [];
      $('#clubLoginCalendar').innerHTML = Array.from({length: 30}, (_, i) => {
        const n = i + 1, reward = rewards[i] || {};
        const claimed = n < club.login_day || (n === club.login_day && club.login_claimed_today);
        const current = n === club.login_day && !club.login_claimed_today;
        const desc = reward.type === 'nova' ? `${fmt(reward.amount)} NOVA` : reward.type === 'cards' ? `Card R${reward.rarity_id}` : reward.type === 'lootbox' ? `Box ${reward.box_id}` : 'Reward';
        return `<div class="club-day ${claimed ? 'claimed' : ''} ${current ? 'current' : ''}"><b>${String(n).padStart(2, '0')}</b><small>${esc(desc)}</small>${claimed ? '<i>✓</i>' : current ? '<i>●</i>' : ''}</div>`;
      }).join('');
      $('#clubLoginProgress').textContent = `Cycle ${club.login_cycle} · Day ${club.login_day} of 30`;
    } catch (e) { toast(e.message, 'error'); }
  }

  function updateClubCost() {
    const plans = state.club?.plans || [];
    const days = Number(state.clubSelectedDays || 0);
    const plan = plans.find(item => Number(item.days) === days) || plans[0];
    if (plan) state.clubSelectedDays = Number(plan.days);
    if ($('#clubPlanLabel')) {
      $('#clubPlanLabel').textContent = plan ? `${Number(plan.days)} days · ${fmt(plan.price)} NOVA` : 'No plans configured';
    }
    const base = Number(plan?.price || 0);
    const fee = Math.round(base * Number(state.club?.net_fee_percent || 0)) / 100;
    if ($('#clubBasePrice')) $('#clubBasePrice').textContent = `${fmt(base)} NOVA`;
    if ($('#clubNetFee')) $('#clubNetFee').textContent = `${fmt(fee)} NOVA (${Number(state.club?.net_fee_percent || 0).toFixed(2)}%)`;
    if ($('#clubPurchaseCost')) $('#clubPurchaseCost').textContent = `${fmt(base + fee)} NOVA`;
  }

  function purchaseClub() {
    const days = Number(state.clubSelectedDays);
    const plan = (state.club?.plans || []).find(item => Number(item.days) === days);
    if (!plan) throw new Error('Choose an available Nova Club plan');
    const price = Number(plan.price);
    const fee = Math.round(price * Number(state.club?.net_fee_percent || 0)) / 100;
    const total = price + fee;
    if (!Number.isFinite(total) || price <= 0) throw new Error('Nova Club price is not configured');
    const key = uuid();
    const details = `<div class="club-checkout-review"><div><span>Membership</span><b>${days} days</b></div><div><span>Subscription price</span><b>${fmt(price)} NOVA</b></div><div><span>Net fee (${Number(state.club?.net_fee_percent || 0).toFixed(2)}%)</span><b>${fmt(fee)} NOVA</b></div><div class="total"><span>Total debit</span><b>${fmt(total)} NOVA</b></div></div><p class="modal-copy">Nova will revalidate this plan, price and your available balance on the server before charging your wallet.</p>`;
    confirmModal('Secure Nova Club checkout', details, async () => {
      const result = await api('/api/club/purchase', {method: 'POST', body: JSON.stringify({days, idempotency_key: key})});
      closeModal();
      playSfx('club');
      toast(`Nova Club extended by ${result.days} days · ${fmt(result.total_debit || result.cost)} NOVA`);
      await loadWallet();
      await loadClub();
    }, 'Purchase', false, true);
  }

  async function claimClubReward() {
    const btn = $('#clubClaimReward');
    if (btn) btn.disabled = true;
    try {
      const result = await api('/api/club/login-reward/claim', {method: 'POST', body: JSON.stringify({})});
      const reward = result.reward || {};
      playSfx('club');
      try { navigator.vibrate?.(16); } catch (_) {}
      toast(reward.type === 'nova' ? `+${fmt(reward.amount)} NOVA` : reward.type === 'cards' ? `Card received: ${reward.name || '#' + reward.character_id}` : 'Login reward received');
      await loadWallet();
      await loadClub();
      const claimedTile = $(`#clubLoginCalendar .club-day.claimed:nth-child(${Number(state.club?.login_day || 1)})`);
      claimedTile?.classList.add('just-claimed');
    } catch (e) {
      if (btn) btn.disabled = false;
      throw e;
    }
  }

  function withdrawClubCashback() {
    const balance = Number(state.club?.cashback_balance || 0);
    const minimum = Number(state.club?.cashback_min_withdraw || 0);
    if (balance < minimum || balance <= 0) throw new Error(`Cashback withdrawal requires at least ${fmt(minimum)} NOVA`);
    const key = uuid();
    confirmModal('Confirm Cashback withdrawal', `Move ${fmt(balance)} NOVA from your Casino Cashback wallet into your main Nova wallet?`, async () => {
      const result = await api('/api/club/cashback/withdraw', {method: 'POST', body: JSON.stringify({idempotency_key: key})});
      closeModal();
      playSfx('win');
      toast(`Transferred ${fmt(result.amount)} NOVA to your main wallet`);
      await loadWallet();
      await loadClub();
    }, 'Withdraw');
  }

  /* ── Slot (1–64) ────────────────────────────────────────────────────── */
  async function loadSlotRules() {
    try {
      const rules = await api('/api/slot/rules');
      state.slot.rules = rules;
      $('#slotBet').min = rules.min_bet;
      $('#slotBet').max = rules.max_bet;
      $('#slotBetRange').textContent = `Min ${fmt(rules.min_bet)} · Max ${fmt(rules.max_bet)} NOVA`;
      $('#slotJackpotMultiplier').textContent = `${Number(rules.jackpot_multiplier || 10).toFixed(2).replace(/\.00$/, '')}×`;
      $('#slotDisabled').classList.toggle('hidden', !!rules.enabled);
      $('#slotPlayButton').disabled = !rules.enabled || state.slot.busy;
      $('#slotOutcome').classList.add('hidden');
    } catch (e) { toast(`Slot settings: ${e.message}`, 'error'); }
  }

  async function playSlot() {
    if (state.slot.busy || !state.slot.rules?.enabled) return;
    state.slot.busy = true;
    state.slot.key ||= uuid();
    const button = $('#slotPlayButton');
    const reels = $$('.slot-reel');
    const rollingSymbols = ['BAR', '🍇', '🍋', '7️⃣'];
    const intervals = [];
    const setReelSymbol = (reel, symbol) => { reel.textContent = symbol; reel.classList.toggle('is-bar', symbol === 'BAR'); reel.classList.toggle('is-seven', symbol === '7️⃣'); };
    button.disabled = true;
    button.textContent = 'VERIFYING ROUND…';
    $('#slotOutcome').classList.add('hidden');
    try {
      const stake = normalizeNovaAmount($('#slotBet').value);
      const result = await api('/api/slot/play', {method: 'POST', body: JSON.stringify({stake, idempotency_key: state.slot.key})});
      button.textContent = 'REELS IN MOTION…';
      reels.forEach((reel, index) => {
        reel.classList.add('spinning');
        intervals[index] = setInterval(() => { setReelSymbol(reel, rollingSymbols[Math.floor(Math.random() * rollingSymbols.length)]); }, 75 + index * 13);
      });
      playSfx('spin');
      for (let index = 0; index < reels.length; index++) {
        await new Promise(resolve => setTimeout(resolve, 480 + index * 260));
        clearInterval(intervals[index]);
        reels[index].classList.remove('spinning');
        setReelSymbol(reels[index], result.symbols[index]);
        reels[index].classList.add('slot-reel-stop');
        setTimeout(() => reels[index].classList.remove('slot-reel-stop'), 420);
        playSfx('stop');
      }
      const won = Number(result.net) > 0;
      $('#slotOutcome').innerHTML = `<span>${result.jackpot ? '✦ 777 JACKPOT ✦' : won ? 'WIN' : 'ROUND COMPLETE'}</span><strong>${fmt(result.payout)} NOVA</strong><small>${won ? '+' : ''}${fmt(result.net)} NOVA net · ${result.jackpot ? `${fmt(result.multiplier || 10)}× jackpot` : 'Server-settled round'}</small>`;
      $('#slotOutcome').classList.remove('hidden', 'revealed');
      void $('#slotOutcome').offsetWidth;
      $('#slotOutcome').classList.add('revealed');
      playSfx(result.jackpot ? 'jackpot' : won ? 'win' : 'lose');
      if (result.jackpot) state.space3D?.pulse?.(1.6);
      else if (won) state.space3D?.pulse?.(0.8);
      state.slot.key = null;
      await loadWallet();
    } catch (error) {
      intervals.forEach(timer => clearInterval(timer));
      reels.forEach(reel => reel.classList.remove('spinning'));
      toast(error.message, 'error');
      if (Number(error.status) >= 400 && Number(error.status) < 500) state.slot.key = null;
    } finally {
      state.slot.busy = false;
      button.disabled = !state.slot.rules?.enabled;
      button.textContent = 'SPIN';
    }
  }

  /* ── Mines Zero-Flicker Incremental Board & Dynamic Edge ────────────── */
  function selectMinesMode(mode) {
    state.mines.mode = mode;
    $$('.mines-mode-card').forEach(card => card.classList.toggle('selected', card.dataset.mode === mode));
    $('#minesCustomFields').classList.toggle('hidden', mode !== 'custom');
  }

  function syncMinesButtonsState() {
    const game = state.mines.game;
    if (!game) return;
    const active = game.status === 'active';
    const busy = state.mines.busy;
    $$('#minesBoard button.mine-tile').forEach(btn => { btn.disabled = !active || busy; });
    if ($('#minesCashoutButton')) $('#minesCashoutButton').disabled = !game.can_cashout || busy;
    if ($('#minesCancelButton')) $('#minesCancelButton').disabled = busy;
  }

  async function loadMines() {
    try {
      const rules = await api('/api/mines/rules');
      state.mines.rules = rules;
      $('#minesStake').min = rules.min_bet;
      $('#minesStake').max = rules.max_bet;
      $('#minesBetRange').textContent = `Min ${fmt(rules.min_bet)} · Max ${fmt(rules.max_bet)} NOVA`;
      $('#minesBombCount').min = rules.custom_min_bombs;
      $('#minesBombCount').max = rules.custom_max_bombs;
      $('#minesBombCount').value = rules.custom_min_bombs;
      $('#minesCustomHint').textContent = `Choose between ${rules.custom_min_bombs} and ${rules.custom_max_bombs} bombs.`;
      const baseEdge = Number(rules.house_edge_percent ?? 6).toFixed(2);
      const maxEdge = Number(rules.dynamic_edge_max_percent ?? rules.house_edge_percent ?? 18).toFixed(2);
      if ($('#minesEdgeBadge')) {
        $('#minesEdgeBadge').textContent = `Dynamic house edge: ${baseEdge}% base → up to ${maxEdge}% as multiplier grows`;
      }
      $('#minesSetupPanel').classList.remove('hidden');
      $('#minesGamePanel').classList.add('hidden');
      selectMinesMode(state.mines.mode || 'bomb');
    } catch (e) {
      toast(`Mines settings: ${e.message}`, 'error');
      return;
    }

    try {
      const game = await api('/api/mines/active');
      if (game && game.status === 'cancelled') {
        state.mines.game = null;
        $('#minesSetupPanel').classList.remove('hidden');
        $('#minesGamePanel').classList.add('hidden');
      } else if (game) {
        state.mines.game = game;
        state.mines.startKey = null;
        state.mines.startFingerprint = null;
        renderMinesGame(game);
      } else {
        state.mines.game = null;
        $('#minesSetupPanel').classList.remove('hidden');
        $('#minesGamePanel').classList.add('hidden');
      }
    } catch (e) {
      state.mines.game = null;
      $('#minesSetupPanel').classList.remove('hidden');
      $('#minesGamePanel').classList.add('hidden');
      toast(`Could not resume your previous Mines round: ${e.message}`, 'error');
    }
  }

  function renderMinesGame(game, {justPickedCell = null} = {}) {
    state.mines.game = game;
    $('#minesSetupPanel').classList.add('hidden');
    $('#minesGamePanel').classList.remove('hidden');

    const safe = new Set(game.revealed_cells || []);
    const hasPicks = Boolean(game.has_picks ?? safe.size > 0);
    $('#minesLiveBet').textContent = `${fmt(game.stake)} NOVA`;
    $('#minesLiveMultiplier').textContent = hasPicks && game.multiplier != null ? `${Number(game.multiplier).toFixed(4)}×` : '—';
    $('#minesLivePayout').textContent = hasPicks && game.cashout_amount != null ? `${fmt(game.cashout_amount)} NOVA` : '—';

    const board = $('#minesBoard');
    const cols = Math.sqrt(game.total_cells);
    const finalBombs = new Set(game.bomb_cells || []);
    const finalSafe = new Set(game.safe_cells || []);
    const finished = ['lost', 'cashed_out'].includes(game.status);
    const active = game.status === 'active';
    const multLabel = hasPicks && game.multiplier != null ? `${Number(game.multiplier).toFixed(2)}×` : 'SAFE';

    const isSameActiveBoard = active && board.dataset.renderedGameId === String(game.game_id) && board.children.length === game.total_cells;
    board.className = `mines-board mines-cols-${cols}${finished ? ' mines-board-final' : ''}`;

    if (isSameActiveBoard) {
      // Patch ONLY newly revealed tiles cleanly without rewriting untouched buttons (zero flicker).
      Array.from(board.children).forEach((node, cell) => {
        if (safe.has(cell)) {
          if (node.tagName === 'BUTTON') {
            const tile = document.createElement('div');
            tile.className = `mine-tile mine-tile-safe${justPickedCell === cell ? ' is-just-revealed' : ''}`;
            tile.innerHTML = `<span>✦</span><small>${multLabel}</small>`;
            node.replaceWith(tile);
          } else {
            const smallEl = node.querySelector('small');
            if (smallEl) smallEl.textContent = multLabel;
          }
        } else if (node.tagName === 'BUTTON') {
          node.disabled = state.mines.busy;
        }
      });
    } else {
      board.dataset.renderedGameId = finished ? '' : String(game.game_id);
      board.innerHTML = Array.from({length: game.total_cells}, (_, cell) => {
        const delay = `${((cell * 37) % 320)}ms`;
        if (finished && finalBombs.has(cell)) return `<div class="mine-tile mine-tile-bomb${game.lost_cell === cell ? ' mine-tile-exploded' : ' mine-tile-revealed'}" style="--reveal-delay:${delay}"><span>✹</span><small>BOMB</small></div>`;
        if (safe.has(cell)) return `<div class="mine-tile mine-tile-safe${justPickedCell === cell ? ' is-just-revealed' : ''}" style="--reveal-delay:${delay}"><span>✦</span><small>${multLabel}</small></div>`;
        if (finished && finalSafe.has(cell)) return `<div class="mine-tile mine-tile-safe mine-tile-showcase" style="--reveal-delay:${delay}"><span>✓</span><small>SAFE</small></div>`;
        return `<button class="mine-tile is-initial-enter" data-action="reveal-mines" data-cell="${cell}" ${active && !state.mines.busy ? '' : 'disabled'} aria-label="Reveal tile"><span>?</span></button>`;
      }).join('');
    }

    const edgeNote = game.effective_house_edge_percent != null && hasPicks ? ` · Dynamic edge ${Number(game.effective_house_edge_percent).toFixed(2)}%` : '';
    const message = game.status === 'lost' ? '💥 A bomb exploded. The full board is revealed below.'
      : game.status === 'cashed_out' ? `✦ Cashed out ${fmt(game.payout || game.cashout_amount)} NOVA. The full board is revealed below.`
      : hasPicks ? `Pick another tile or cash out now${edgeNote}.` : 'Choose your first tile to reveal.';
    $('#minesGameMessage').textContent = message;
    $('#minesCashoutButton').disabled = !game.can_cashout || state.mines.busy;
    $('#minesCashoutButton').classList.toggle('hidden', !active);
    $('#minesCashoutButton').textContent = hasPicks && game.cashout_amount != null ? `Cash out ${fmt(game.cashout_amount)} NOVA` : 'Cash out';
    $('#minesCancelButton').classList.toggle('hidden', !game.can_cancel || !active);
    $('#minesCancelButton').disabled = state.mines.busy;
    $('.mines-new-game').classList.toggle('hidden', active);
  }

  async function startMines() {
    if (state.mines.busy) return;
    const stake = $('#minesStake').value;
    let customBombs = null;
    if (state.mines.mode === 'custom') customBombs = Number($('#minesBombCount').value);
    try {
      const normalizedStake = normalizeNovaAmount(stake);
      const fingerprint = JSON.stringify({mode: state.mines.mode, stake: normalizedStake, custom_bombs: customBombs});
      if (!state.mines.startKey || state.mines.startFingerprint !== fingerprint) {
        state.mines.startKey = uuid();
        state.mines.startFingerprint = fingerprint;
      }
      state.mines.busy = true;
      const game = await api('/api/mines/start', {method: 'POST', body: JSON.stringify({
        mode: state.mines.mode, stake: normalizedStake, custom_bombs: customBombs, idempotency_key: state.mines.startKey,
      })});
      state.mines.startKey = null;
      state.mines.startFingerprint = null;
      state.mines.busy = false;
      renderMinesGame(game);
      await loadWallet();
    } catch (e) {
      state.mines.busy = false;
      if (e.status >= 400 && e.status < 500) { state.mines.startKey = null; state.mines.startFingerprint = null; }
      toast(e.message, 'error');
      try { await loadMines(); if (state.mines.game) { state.mines.startKey = null; state.mines.startFingerprint = null; await loadWallet(); } } catch (_) {}
    } finally {
      state.mines.busy = false;
      syncMinesButtonsState();
    }
  }

  async function revealMines(cell) {
    if (!state.mines.game || state.mines.busy || state.mines.game.status !== 'active') return;
    state.mines.busy = true;
    syncMinesButtonsState();
    const chosenCell = Number(cell);
    try {
      const game = await api('/api/mines/reveal', {method: 'POST', body: JSON.stringify({game_id: state.mines.game.game_id, cell: chosenCell})});
      state.mines.busy = false;
      renderMinesGame(game, {justPickedCell: chosenCell});
      if (game.status === 'lost') { playSfx('bomb'); toast('Boom! The stake was lost.', 'error'); await loadWallet(); }
      else playSfx('safe');
    } catch (e) {
      state.mines.busy = false;
      toast(e.message, 'error');
    } finally {
      state.mines.busy = false;
      syncMinesButtonsState();
    }
  }

  async function cashoutMines() {
    if (!state.mines.game || state.mines.busy) return;
    state.mines.busy = true;
    syncMinesButtonsState();
    try {
      const game = await api('/api/mines/cashout', {method: 'POST', body: JSON.stringify({game_id: state.mines.game.game_id})});
      state.mines.busy = false;
      renderMinesGame(game);
      await loadWallet();
      toast(`Cashed out ${fmt(game.payout)} NOVA`);
      playSfx('win');
    } catch (e) {
      state.mines.busy = false;
      toast(e.message, 'error');
    } finally {
      state.mines.busy = false;
      syncMinesButtonsState();
    }
  }

  function cancelMines() {
    const game = state.mines.game;
    if (!game?.can_cancel || state.mines.busy) throw new Error('This Mines round can no longer be cancelled');
    confirmModal('Return your Mines stake?', `No tile has been selected. The server will verify that the round is untouched and return ${fmt(game.stake)} NOVA to your available wallet.`, async () => {
      state.mines.busy = true;
      try {
        const result = await api('/api/mines/cancel', {method: 'POST', body: JSON.stringify({game_id: game.game_id})});
        state.mines.game = null;
        $('#minesBoard').dataset.renderedGameId = '';
        closeModal();
        $('#minesGamePanel').classList.add('hidden');
        $('#minesSetupPanel').classList.remove('hidden');
        toast(`Round cancelled · ${fmt(result.refund_amount || game.stake)} NOVA returned`);
        await loadWallet();
      } finally { state.mines.busy = false; }
    }, 'Return stake');
  }

  /* ── Plinko Cosmic Board ────────────────────────────────────────────── */
  function selectPlinkoRisk(risk) {
    if (!['low', 'medium', 'high'].includes(risk)) return;
    state.plinko.risk = risk;
    $$('.plinko-risk-card').forEach(card => card.classList.toggle('selected', card.dataset.risk === risk));
    $('#plinkoRiskBadge').textContent = `${risk.toUpperCase()} RISK`;
    if (state.plinko.rules) renderPlinkoBoard();
  }

  function renderPlinkoBoard() {
    const rules = state.plinko.rules;
    if (!rules) return;
    const values = rules.multipliers?.[state.plinko.risk] || [];
    const pegs = [];
    for (let row = 0; row < rules.rows; row++) {
      for (let col = 0; col <= row; col++) {
        const x = 170 + (col - row / 2) * 24;
        const y = 22 + row * 24;
        pegs.push(`<circle class="plinko-peg" id="plinkoPeg-${row}-${col}" cx="${x}" cy="${y}" r="3.3"/>`);
      }
    }
    const buckets = values.map((value, index) => {
      const x = 14 + index * 24;
      return `<g class="plinko-bucket" id="plinkoBucket-${index}"><rect x="${x}" y="340" width="24" height="37" rx="4"/><text x="${x + 12}" y="362">${Number(value).toFixed(2)}×</text></g>`;
    }).join('');
    $('#plinkoSvg').innerHTML = `
      <defs>
        <radialGradient id="plinkoBallFill"><stop offset="0%" stop-color="#ffffff"/><stop offset="42%" stop-color="#ffe59b"/><stop offset="100%" stop-color="#ff9c45"/></radialGradient>
        <linearGradient id="plinkoTrailGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#9e8aff"/><stop offset="55%" stop-color="#5ce0e6"/><stop offset="100%" stop-color="#ffd477"/></linearGradient>
        <filter id="plinkoGlow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="4" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
        <linearGradient id="plinkoRail" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9e8aff"/><stop offset="1" stop-color="#54d4db"/></linearGradient>
      </defs>
      <path class="plinko-rail" d="M170 7 L18 329 M170 7 L322 329"/>
      <path class="plinko-top-line" d="M145 10 Q170 -1 195 10"/>
      <g class="plinko-pegs">${pegs.join('')}</g>
      <polyline id="plinkoTrail" class="plinko-trail" points=""/>
      <g class="plinko-buckets">${buckets}</g>
      <circle id="plinkoBall" class="plinko-ball" cx="170" cy="8" r="7" visibility="hidden"/>
    `;
  }

  async function animatePlinko(path, slot) {
    const ball = $('#plinkoBall');
    const trail = $('#plinkoTrail');
    if (!ball || !trail) return;
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    let x = 170, y = 8, rights = 0;
    const points = [`${x.toFixed(2)},${y.toFixed(2)}`];
    ball.setAttribute('visibility', 'visible');
    ball.setAttribute('cx', String(x)); ball.setAttribute('cy', String(y));
    trail.setAttribute('points', points[0]);

    const moveTo = (targetX, targetY, duration) => new Promise(resolve => {
      const started = performance.now();
      const fromX = x, fromY = y;
      const frame = now => {
        const progress = reduced ? 1 : Math.min(1, (now - started) / duration);
        const eased = 1 - Math.pow(1 - progress, 3);
        const currentX = fromX + (targetX - fromX) * eased;
        const currentY = fromY + (targetY - fromY) * eased;
        ball.setAttribute('cx', currentX.toFixed(2));
        ball.setAttribute('cy', currentY.toFixed(2));
        trail.setAttribute('points', [...points, `${currentX.toFixed(2)},${currentY.toFixed(2)}`].join(' '));
        if (progress < 1) requestAnimationFrame(frame);
        else { x = targetX; y = targetY; points.push(`${x.toFixed(2)},${y.toFixed(2)}`); resolve(); }
      };
      requestAnimationFrame(frame);
    });

    for (let row = 0; row < path.length; row++) {
      const peg = document.getElementById(`plinkoPeg-${row}-${rights}`);
      peg?.classList.add('peg-hit'); playSfx('peg');
      if (peg) window.setTimeout(() => peg.classList.remove('peg-hit'), 360);
      x += Number(path[row]) === 1 ? 12 : -12;
      await moveTo(x, 44 + row * 24, reduced ? 1 : 102);
      if (Number(path[row]) === 1) rights += 1;
    }
    await moveTo(26 + 24 * Number(slot), 330, reduced ? 1 : 128);
    $$('.plinko-bucket').forEach(bucket => bucket.classList.remove('bucket-hit'));
    document.getElementById(`plinkoBucket-${Number(slot)}`)?.classList.add('bucket-hit');
    ball.classList.add('plinko-ball-landed');
  }

  async function loadPlinko() {
    try {
      const rules = await api('/api/plinko/rules');
      state.plinko.rules = rules;
      $('#plinkoStake').min = rules.min_bet;
      $('#plinkoStake').max = rules.max_bet;
      $('#plinkoBetRange').textContent = `Min ${fmt(rules.min_bet)} · Max ${fmt(rules.max_bet)} NOVA`;
      $('#plinkoDisabled').classList.toggle('hidden', !!rules.enabled);
      $('#plinkoDropButton').disabled = !rules.enabled || state.plinko.busy;
      $('#plinkoOutcome').classList.add('hidden');
      renderPlinkoBoard();
      selectPlinkoRisk(state.plinko.risk);
    } catch (e) { toast(`Plinko settings: ${e.message}`, 'error'); }
  }

  async function dropPlinko() {
    if (state.plinko.busy || !state.plinko.rules?.enabled) return;
    state.plinko.busy = true;
    state.plinko.key ||= uuid();
    $('#plinkoDropButton').disabled = true;
    $('#plinkoStake').disabled = true;
    $$('.plinko-risk-card').forEach(card => { card.disabled = true; });
    $('#plinkoDropButton').innerHTML = 'Ball in motion… <span>✦</span>';
    $('#plinkoOutcome').classList.add('hidden');
    renderPlinkoBoard();
    try {
      const stake = normalizeNovaAmount($('#plinkoStake').value);
      const result = await api('/api/plinko/drop', {
        method: 'POST',
        body: JSON.stringify({risk: state.plinko.risk, stake, idempotency_key: state.plinko.key}),
      });
      await animatePlinko(result.path || [], result.slot);
      const won = Number(result.net || 0) > 0;
      playSfx(won ? 'win' : 'lose');
      $('#plinkoOutcome').innerHTML = `<span class="plinko-outcome-kicker">${won ? 'NICE DROP' : 'ROUND COMPLETE'}</span><strong>${Number(result.multiplier).toFixed(4)}×</strong><span>${fmt(result.payout)} NOVA payout</span><small>${won ? '+' : ''}${fmt(result.net)} NOVA net · ${String(result.risk).toUpperCase()} risk</small>`;
      $('#plinkoOutcome').classList.remove('hidden', 'revealed');
      void $('#plinkoOutcome').offsetWidth;
      $('#plinkoOutcome').classList.add('revealed');
      state.plinko.result = result;
      state.plinko.key = null;
      await loadWallet();
    } catch (e) {
      toast(e.message, 'error');
      const status = Number(e.status || 0);
      if ((status >= 400 && status < 500) || /unavailable|bet must be between|insufficient available|choose low|invalid nova amount|nova amounts support/.test(String(e.message || '').toLowerCase())) state.plinko.key = null;
    } finally {
      state.plinko.busy = false;
      $('#plinkoStake').disabled = false;
      $$('.plinko-risk-card').forEach(card => { card.disabled = false; });
      $('#plinkoDropButton').disabled = !state.plinko.rules?.enabled;
      $('#plinkoDropButton').innerHTML = 'Drop the ball <span>✦</span>';
    }
  }

  /* ── Owner Control Panel: Visual LootBox Studio & Settings ──────────── */
  const LOOTBOX_PRESETS = {
    epic: {name: 'Epic Vault', price: '120.00', theme_color: '#8c52ff', preset: 'epic'},
    legendary: {name: 'Legendary Chest', price: '350.00', theme_color: '#ff8c24', preset: 'legendary'},
    ultimate: {name: 'Ultimate Nova', price: '950.00', theme_color: '#d946ef', preset: 'ultimate'},
    custom: {name: 'Custom Crate', price: '75.00', theme_color: '#548cf8', preset: 'custom'},
  };

  function renderAllowedRarityChecks(id, selected) {
    const el = $(`#${id}`);
    if (!el) return;
    const allow = new Set((selected || []).map(Number));
    el.innerHTML = state.rarities.map(r => `<label class="rarity-check"><input type="checkbox" value="${r.rarity_id}" ${allow.has(Number(r.rarity_id)) ? 'checked' : ''}/><span>${esc(r.emoji || '✧')} ${esc(r.name)}</span></label>`).join('');
  }
  function selectedRarities(id) { return $$('#' + id + ' input[type=checkbox]:checked').map(x => Number(x.value)); }

  function renderClubPlans(plans) {
    state.clubPlans = JSON.parse(JSON.stringify(plans || []));
    $('#clubPlanEditor').innerHTML = state.clubPlans.map((plan, index) => `<div class="club-plan-row"><label><span>Days</span><input class="text-input" type="number" min="1" max="365" data-club-plan-days="${index}" value="${Number(plan.days)}" /></label><label><span>Price (NOVA)</span><input class="text-input" type="number" min="0.01" step="0.01" data-club-plan-price="${index}" value="${esc(plan.price)}" /></label><button class="danger-button small-button" data-action="remove-club-plan" data-index="${index}" ${state.clubPlans.length <= 1 ? 'disabled' : ''}>Remove</button></div>`).join('');
  }
  function readClubPlans() {
    return $$('#clubPlanEditor .club-plan-row').map(row => ({
      days: Number(row.querySelector('[data-club-plan-days]').value),
      price: row.querySelector('[data-club-plan-price]').value.trim(),
    }));
  }

  function renderClubRewardEditor(rewards) {
    const defaults = Array.from({length: 30}, (_, i) => rewards[i] || {type: 'nova', amount: '10.00'});
    $('#clubLoginRewards').innerHTML = defaults.map((reward, index) => {
      const type = reward.type || 'nova';
      return `<div class="club-reward-row"><b>Day ${index + 1}</b><select data-club-reward-type><option value="nova" ${type === 'nova' ? 'selected' : ''}>NOVA</option><option value="cards" ${type === 'cards' ? 'selected' : ''}>Random card</option><option value="lootbox" ${type === 'lootbox' ? 'selected' : ''}>LootBox</option></select><input data-club-reward-field="nova" class="text-input ${type === 'nova' ? '' : 'hidden'}" placeholder="NOVA amount" value="${esc(reward.amount || '10.00')}"/><input data-club-reward-field="cards" class="text-input ${type === 'cards' ? '' : 'hidden'}" type="number" placeholder="Rarity ID" value="${esc(reward.rarity_id ?? '')}"/><input data-club-reward-field="lootbox" class="text-input ${type === 'lootbox' ? '' : 'hidden'}" placeholder="LootBox ID" value="${esc(reward.box_id || '')}"/></div>`;
    }).join('');
  }
  function readClubRewardEditor() {
    return $$('#clubLoginRewards .club-reward-row').map(row => {
      const type = row.querySelector('[data-club-reward-type]').value;
      if (type === 'nova') return {type, amount: row.querySelector('[data-club-reward-field="nova"]').value.trim()};
      if (type === 'cards') return {type, rarity_id: Number(row.querySelector('[data-club-reward-field="cards"]').value)};
      return {type, box_id: row.querySelector('[data-club-reward-field="lootbox"]').value.trim()};
    });
  }

  function syncLootboxBuilderFromDom() {
    const cards = $$('#lootboxBuilder .lootbox-builder-card');
    if (!cards.length) return state.lootboxBoxes;
    state.lootboxBoxes = cards.map(card => {
      const prizes = Array.from(card.querySelectorAll('.lootbox-prize-row')).map(pRow => {
        const rewards = Array.from(pRow.querySelectorAll('.lootbox-reward-item')).map(rItem => {
          const type = rItem.querySelector('[data-reward-type]').value;
          if (type === 'nova') {
            return {type: 'nova', amount: rItem.querySelector('[data-reward-amount]').value.trim()};
          }
          const rawRarity = rItem.querySelector('[data-reward-rarity]').value;
          const rawQty = rItem.querySelector('[data-reward-quantity]').value;
          return {
            type: 'cards',
            rarity_id: rawRarity === '' ? null : Number(rawRarity),
            quantity: Number(rawQty),
          };
        });
        const rawChance = Number(pRow.querySelector('[data-prize-chance]').value);
        return {
          name: pRow.querySelector('[data-prize-name]').value.trim(),
          chance: Number.isFinite(rawChance) ? Math.round(rawChance * 100) / 100 : 0,
          rewards,
        };
      });
      return {
        id: card.querySelector('[data-box-id-input]').value.trim().toLowerCase(),
        name: card.querySelector('[data-box-name-input]').value.trim(),
        price: card.querySelector('[data-box-price-input]').value.trim(),
        preset: card.querySelector('[data-box-preset-input]').value,
        theme_color: card.querySelector('[data-box-color-input]').value,
        enabled: card.querySelector('[data-box-enabled-input]').checked,
        prizes,
      };
    });
    return state.lootboxBoxes;
  }

  function renderLootboxBuilder(boxes) {
    state.lootboxBoxes = JSON.parse(JSON.stringify(boxes || []));
    const root = $('#lootboxBuilder');
    if (!root) return;
    if (!state.lootboxBoxes.length) {
      const hasLegacy = Boolean((state.settings?.lootbox_prizes || []).length);
      root.innerHTML = `<div class="empty-state"><p>No LootBoxes created yet. Tap Epic, Legendary, or Ultimate above to build one visually.</p>${hasLegacy ? `<button class="outline-button small-button" style="margin-top:10px" data-action="import-legacy-lootbox">Import Classic LootBox</button>` : ''}</div>`;
      updateLootboxGrantChoices(state.lootboxBoxes);
      return;
    }

    const rarityOptions = state.rarities.map(r => `<option value="${esc(r.rarity_id)}">${esc(r.emoji || '✧')} ${esc(r.name)} · ID ${esc(r.rarity_id)}</option>`).join('');
    root.innerHTML = state.lootboxBoxes.map((box, boxIdx) => {
      const preset = LOOTBOX_PRESETS[box.preset] ? box.preset : 'custom';
      const accent = /^#[0-9a-f]{6}$/i.test(box.theme_color || '') ? box.theme_color : LOOTBOX_PRESETS[preset].theme_color;
      const prizes = box.prizes || [];
      const chanceSum = prizes.reduce((acc, p) => acc + (Number.isFinite(Number(p.chance)) ? Number(p.chance) : 0), 0);
      const sumOk = Math.abs(chanceSum - 100) < 0.005;

      const prizesHtml = prizes.map((prize, pIdx) => {
        const rewardList = prize.rewards || [];
        const rewardsHtml = rewardList.map((reward, rIdx) => {
          const rType = reward.type === 'cards' ? 'cards' : 'nova';
          return `<div class="lootbox-reward-item">
            <div class="lootbox-reward-head"><strong>Reward ${rIdx + 1}</strong><button type="button" class="danger-button tiny-button" data-action="lb-remove-reward" data-box="${boxIdx}" data-prize="${pIdx}" data-reward="${rIdx}" ${rewardList.length <= 1 ? 'disabled' : ''}>Remove</button></div>
            <label><span>Type</span><select class="text-input" data-reward-type><option value="nova" ${rType === 'nova' ? 'selected' : ''}>NOVA</option><option value="cards" ${rType === 'cards' ? 'selected' : ''}>Cards</option></select></label>
            <label class="reward-nova-field ${rType === 'nova' ? '' : 'hidden'}"><span>NOVA amount</span><input class="text-input" data-reward-amount type="number" min="0.01" step="0.01" value="${esc(reward.amount ?? '10.00')}" /></label>
            <div class="reward-cards-fields ${rType === 'cards' ? '' : 'hidden'}">
              <label><span>Rarity</span><select class="text-input" data-reward-rarity><option value="">Choose rarity…</option>${rarityOptions}</select></label>
              <label><span>Qty</span><input class="text-input" data-reward-quantity type="number" min="1" max="10" step="1" value="${esc(reward.quantity ?? 1)}" /></label>
            </div>
          </div>`;
        }).join('');

        return `<div class="lootbox-prize-row">
          <div class="lootbox-prize-fields">
            <label><span>Prize name</span><input class="text-input" data-prize-name maxlength="80" value="${esc(prize.name || '')}" /></label>
            <label><span>Chance (%)</span><input class="text-input" data-prize-chance type="number" min="0.01" max="100" step="0.01" value="${esc(prize.chance ?? '')}" /></label>
          </div>
          <div class="lootbox-reward-list">${rewardsHtml}</div>
          <div class="lootbox-prize-foot">
            <button type="button" class="outline-button tiny-button" data-action="lb-add-reward" data-box="${boxIdx}" data-prize="${pIdx}">＋ Reward item</button>
            <button type="button" class="danger-button tiny-button" data-action="lb-remove-prize" data-box="${boxIdx}" data-prize="${pIdx}">Remove prize</button>
          </div>
        </div>`;
      }).join('');

      return `<article class="lootbox-builder-card" data-box-index="${boxIdx}" style="--box-accent:${esc(accent)}">
        <div class="lootbox-builder-head">
          <div class="lootbox-builder-title">
            <span class="lootbox-preset-badge">${esc(preset)}</span>
            <strong>${esc(box.name || box.id || `Crate ${boxIdx + 1}`)}</strong>
          </div>
          <div class="row-actions">
            <label class="toggle-setting" style="padding:5px 9px;gap:8px"><span>Enabled</span><input type="checkbox" data-box-enabled-input ${box.enabled ? 'checked' : ''} /></label>
            <button type="button" class="danger-button tiny-button" data-action="lb-remove-box" data-box="${boxIdx}">Delete</button>
          </div>
        </div>
        <div class="form-grid">
          <label><span>Display name</span><input class="text-input" data-box-name-input maxlength="50" value="${esc(box.name || '')}" /></label>
          <label><span>Box ID (a-z, 0-9, -, _)</span><input class="text-input" data-box-id-input maxlength="32" value="${esc(box.id || '')}" /></label>
          <label><span>Price (NOVA)</span><input class="text-input" data-box-price-input type="number" min="0" step="0.01" value="${esc(box.price ?? '50.00')}" /></label>
          <label><span>Preset</span>
            <select class="text-input" data-box-preset-input>
              <option value="epic" ${preset === 'epic' ? 'selected' : ''}>Epic</option>
              <option value="legendary" ${preset === 'legendary' ? 'selected' : ''}>Legendary</option>
              <option value="ultimate" ${preset === 'ultimate' ? 'selected' : ''}>Ultimate</option>
              <option value="custom" ${preset === 'custom' ? 'selected' : ''}>Custom</option>
            </select>
          </label>
          <label><span>Accent colour</span><input class="text-input" data-box-color-input type="color" value="${esc(accent)}" /></label>
        </div>
        <div class="lootbox-chance-bar-wrap">
          <div class="lootbox-chance-bar-top">
            <span>Prize pool chance allocation</span>
            <strong data-chance-total style="color:${sumOk ? 'var(--green)' : 'var(--danger)'}">${chanceSum.toFixed(2)}% / 100.00%</strong>
          </div>
          <div class="lootbox-chance-bar"><div class="lootbox-chance-fill ${sumOk ? 'ok' : 'bad'}" data-chance-fill style="width:${Math.min(100, Math.max(0, chanceSum))}%"></div></div>
        </div>
        <div class="lootbox-prize-editor">${prizesHtml || '<div class="muted-note">Add prizes totalling 100.00%.</div>'}</div>
        <button type="button" class="outline-button small-button" data-action="lb-add-prize" data-box="${boxIdx}">＋ Add prize</button>
      </article>`;
    }).join('');

    // Bind selected rarity IDs after innerHTML (auto-choosing default rarity only if reward is already typed as cards)
    $$('#lootboxBuilder .lootbox-builder-card').forEach((cardEl, boxIdx) => {
      const box = state.lootboxBoxes[boxIdx];
      cardEl.querySelectorAll('.lootbox-prize-row').forEach((pRow, pIdx) => {
        const rewards = box?.prizes?.[pIdx]?.rewards || [];
        pRow.querySelectorAll('[data-reward-rarity]').forEach((select, rIdx) => {
          if (rewards[rIdx]?.rarity_id != null && rewards[rIdx].rarity_id !== '') select.value = String(rewards[rIdx].rarity_id);
          else if (rewards[rIdx]?.type === 'cards' && state.rarities.length) select.value = String(state.rarities[0].rarity_id);
        });
      });
    });

    updateLootboxGrantChoices(state.lootboxBoxes);
  }

  function refreshLootboxChanceBars() {
    $$('#lootboxBuilder .lootbox-builder-card').forEach(cardEl => {
      const chances = Array.from(cardEl.querySelectorAll('[data-prize-chance]')).map(i => Number(i.value) || 0);
      const sum = chances.reduce((a, b) => a + b, 0);
      const ok = Math.abs(sum - 100) < 0.005;
      const totEl = cardEl.querySelector('[data-chance-total]');
      const fillEl = cardEl.querySelector('[data-chance-fill]');
      if (totEl) { totEl.textContent = `${sum.toFixed(2)}% / 100.00%`; totEl.style.color = ok ? 'var(--green)' : 'var(--danger)'; }
      if (fillEl) { fillEl.style.width = `${Math.min(100, Math.max(0, sum))}%`; fillEl.className = `lootbox-chance-fill ${ok ? 'ok' : 'bad'}`; }
    });
  }

  function readLootboxCatalogue() {
    const boxes = syncLootboxBuilderFromDom();
    if (!Array.isArray(boxes)) throw new Error('Invalid LootBox list');
    const seenIds = new Set();
    const cleanedBoxes = [];
    for (let i = 0; i < boxes.length; i++) {
      const box = boxes[i];
      if (!box.id || !/^[a-z0-9_-]{2,32}$/.test(box.id)) throw new Error(`Box #${i + 1}: ID must be 2–32 lowercase letters, numbers, - or _`);
      if (seenIds.has(box.id)) throw new Error(`Duplicate LootBox ID "${box.id}". Each box must have a unique ID.`);
      seenIds.add(box.id);
      if (!box.name) throw new Error(`Box ${box.id}: display name is required`);
      const priceNum = Number(box.price);
      if (!Number.isFinite(priceNum) || priceNum < 0) throw new Error(`Box "${box.name}": price must be 0 or greater`);
      const prizes = box.prizes || [];
      if (box.enabled && !prizes.length) throw new Error(`Box "${box.name}" must contain at least 1 prize before enabling`);
      let basisSum = 0;
      const cleanedPrizes = prizes.map((p, pIdx) => {
        if (!p.name) throw new Error(`Box "${box.name}", prize #${pIdx + 1} needs a name`);
        const chanceNum = Number(p.chance);
        if (!Number.isFinite(chanceNum) || chanceNum < 0.01 || chanceNum > 100) {
          throw new Error(`Box "${box.name}", "${p.name}": chance must be between 0.01% and 100%`);
        }
        const chanceRounded = Math.round(chanceNum * 100) / 100;
        basisSum += Math.round(chanceRounded * 100);
        const rewards = p.rewards || [];
        if (!rewards.length) throw new Error(`Box "${box.name}", "${p.name}" must contain at least 1 reward item`);
        const cleanedRewards = rewards.map((r, rIdx) => {
          if (r.type === 'nova') {
            const amt = Number(r.amount);
            if (!Number.isFinite(amt) || amt <= 0) throw new Error(`Box "${box.name}", "${p.name}", reward #${rIdx + 1}: NOVA amount must be > 0`);
            return {type: 'nova', amount: amt.toFixed(2)};
          }
          const rid = Number(r.rarity_id);
          const qty = Number(r.quantity);
          if (!Number.isInteger(rid) || rid <= 0) throw new Error(`Box "${box.name}", "${p.name}", reward #${rIdx + 1}: choose a valid card rarity`);
          if (!Number.isInteger(qty) || qty < 1 || qty > 10) throw new Error(`Box "${box.name}", "${p.name}", reward #${rIdx + 1}: card quantity must be 1–10`);
          return {type: 'cards', rarity_id: rid, quantity: qty};
        });
        return {name: p.name, chance: chanceRounded, rewards: cleanedRewards};
      });
      if ((box.enabled || cleanedPrizes.length > 0) && basisSum !== 10000) {
        throw new Error(`Box "${box.name}" prize chances must total 100.00% (currently ${(basisSum / 100).toFixed(2)}%)`);
      }
      cleanedBoxes.push({
        id: box.id,
        name: box.name,
        price: priceNum.toFixed(2),
        enabled: Boolean(box.enabled),
        theme_color: /^#[0-9a-f]{6}$/i.test(box.theme_color || '') ? box.theme_color : '#8c52ff',
        preset: box.preset || 'custom',
        prizes: cleanedPrizes,
      });
    }
    return cleanedBoxes;
  }

  function updateLootboxGrantChoices(boxes) {
    const select = $('#lootboxGrantBox');
    if (!select) return;
    const options = (boxes || []).filter(box => box.enabled).map(box => ({id: String(box.id), name: String(box.name || box.id)}));
    if (!options.length && !(boxes || []).length && state.settings?.lootbox_enabled) options.push({id: 'classic', name: 'Classic LootBox'});
    select.innerHTML = options.map(box => `<option value="${esc(box.id)}">${esc(box.name)}</option>`).join('');
    if (!options.length) select.innerHTML = '<option value="">No enabled LootBoxes</option>';
  }

  async function grantFreeLootbox() {
    const boxId = $('#lootboxGrantBox').value;
    const target = $('#lootboxGrantTarget').value.trim();
    if (!boxId) throw new Error('Enable or configure a LootBox model first');
    if (!target || (target.toLowerCase() !== 'all' && !/^\d+$/.test(target))) throw new Error("Target must be 'all' or a Telegram user ID");
    const key = uuid();
    confirmModal('Grant a free LootBox opening', `Grant one opening of ${$('#lootboxGrantBox').selectedOptions[0]?.textContent || boxId} to ${target.toLowerCase() === 'all' ? 'all players' : `player ${target}`}? This grant cannot be recalled.`, async () => {
      const result = await api('/api/owner/lootbox/free-open', {method: 'POST', body: JSON.stringify({box_id: boxId, target, idempotency_key: key})});
      closeModal();
      toast(target.toLowerCase() === 'all' ? 'Free opening campaign created' : 'Free LootBox opening granted');
      await loadControlPanel();
      return result;
    }, 'Grant opening', true);
  }

  async function loadControlPanel() {
    if (!state.user?.is_owner) return;
    try {
      const [stats, settings, codes, treasury] = await Promise.all([
        api('/api/owner/overview').catch(error => {
          console.warn('Owner overview could not be loaded:', error);
          return null;
        }),
        api('/api/owner/settings'),
        api('/api/owner/airdrops'),
        api('/api/owner/treasury'),
      ]);
      state.settings = settings;
      if (stats) {
        $('#ownerStats').innerHTML = [
          ['Wallets', stats.wallets], ['Circulating NOVA', fmt(stats.circulating_supply)],
          ['Available NOVA', fmt(stats.available_supply)], ['Locked NOVA', fmt(stats.locked_supply)],
          ['Average wallet', fmt(stats.average_wallet)], ['Active listings', stats.counts.active_marketplace],
          ['Active auctions', stats.counts.active_auctions], ['Pending buy requests', stats.counts.pending_purchase_requests || 0],
          ['Registered players', stats.counts.players || stats.wallets], ['Nova admins', stats.counts.admins], ['Treasury', fmt(stats.treasury.balance)],
        ].map(([a, b]) => `<div class="stat-card"><span>${esc(a)}</span><strong>${esc(b)}</strong></div>`).join('');
      } else {
        $('#ownerStats').innerHTML = '<div class="muted-note">Statistics are temporarily unavailable. Settings below are still editable.</div>';
      }

      if ($('#homeShowcaseRarity')) {
        $('#homeShowcaseRarity').innerHTML = `<option value="">Auto (highest rarity with cards)</option>` +
          state.rarities.map(r => `<option value="${esc(r.rarity_id)}">${esc(r.emoji || '✧')} ${esc(r.name)} (ID ${esc(r.rarity_id)})</option>`).join('');
        $('#homeShowcaseRarity').value = settings.home_showcase_rarity_id == null ? '' : String(settings.home_showcase_rarity_id);
      }

      $('#transferFee').value = settings.transfer_fee_percent;
      $('#transferCap').value = settings.transfer_fee_cap;
      $('#transferMin').value = settings.min_transfer;
      $('#marketFee').value = settings.marketplace_fee_percent;
      $('#marketCap').value = settings.marketplace_fee_cap;
      $('#dailyClaims').value = settings.daily_claims;
      $('#dailyMin').value = settings.daily_reward_min;
      $('#dailyMax').value = settings.daily_reward_max;
      $('#auctionFee').value = settings.auction_fee_percent;
      $('#auctionCap').value = settings.auction_fee_cap;
      $('#auctionExtension').value = settings.auction_extension_minutes;
      renderAuctionBidSteps(settings.auction_bid_steps || []);

      renderLootboxBuilder(settings.lootboxes || []);

      $('#clubPricePerDaySetting').value = settings.nova_club_price_per_day;
      $('#clubNetFeeSetting').value = settings.nova_club_net_fee_percent ?? 3;
      renderClubPlans(settings.nova_club_plans || [{days: 30, price: String(Number(settings.nova_club_price_per_day || 0) * 30)}]);
      $('#cashbackEnabled').checked = !!settings.cashback_enabled;
      $('#cashbackPercent').value = settings.cashback_percent;
      $('#cashbackMinimum').value = settings.cashback_min_withdraw;
      renderClubRewardEditor(settings.club_login_rewards || []);

      $('#slotEnabled').checked = !!settings.slot_enabled;
      $('#slotMinBet').value = settings.slot_min_bet;
      $('#slotMaxBet').value = settings.slot_max_bet;
      renderSlotScoreRanges(settings.slot_score_ranges || []);
      const jackpotBand = (settings.slot_score_ranges || []).find(item => Number(item.min_score) <= 64 && Number(item.max_score) >= 64);
      $('#slotJackpotSettingMultiplier').textContent = `${Number(jackpotBand?.multiplier ?? 10).toFixed(2).replace(/\.00$/, '')}×`;

      renderAllowedRarityChecks('marketplaceRarityAllow', settings.marketplace_allowed_rarities || []);
      renderAllowedRarityChecks('auctionRarityAllow', settings.auction_allowed_rarities || []);

      $('#minesMinBet').value = settings.mines_min_bet;
      $('#minesMaxBet').value = settings.mines_max_bet;
      $('#minesHouseEdge').value = settings.mines_house_edge_percent;
      if ($('#minesDynamicMaxEdge')) $('#minesDynamicMaxEdge').value = settings.mines_dynamic_edge_max_percent ?? 18;
      $('#minesCustomMin').value = settings.mines_custom_min_bombs;
      $('#minesCustomMax').value = settings.mines_custom_max_bombs;

      $('#plinkoEnabled').checked = !!settings.plinko_enabled;
      $('#plinkoMinBet').value = settings.plinko_min_bet;
      $('#plinkoMaxBet').value = settings.plinko_max_bet;
      $('#plinkoHouseEdge').value = settings.plinko_house_edge_percent;
      renderPlinkoMultipliers('plinkoLowMultipliers', settings.plinko_low_multipliers || []);
      renderPlinkoMultipliers('plinkoMediumMultipliers', settings.plinko_medium_multipliers || []);
      renderPlinkoMultipliers('plinkoHighMultipliers', settings.plinko_high_multipliers || []);

      $('#treasuryBalance').textContent = `${fmt(treasury.balance)} NOVA`;
      $('#treasuryAddress').textContent = treasury.address || 'nova_—';
      if ($('#novaPriceMinUsd')) $('#novaPriceMinUsd').value = Number(settings.nova_price_min_usd ?? 0.01).toFixed(4);
      if ($('#novaPriceMaxUsd')) $('#novaPriceMaxUsd').value = Number(settings.nova_price_max_usd ?? 0.15).toFixed(4);
      $('#airdropAdminList').innerHTML = codes.length ? codes.map(x => `<div class="admin-code-row"><span><b>${esc(x.code)}</b><br><small>${fmt(x.reward)} NOVA · ${x.used_count}/${x.max_uses ?? '—'} uses${x.custom_limit === false ? ' · default cap' : ''}</small></span><strong>${esc(x.status)}</strong></div>`).join('') : '<div class="muted-note">No codes created yet</div>';
    } catch (e) { toast(e.message, 'error'); }
  }

  async function saveSettings(values, afterSave = null) {
    const summary = Object.entries(values).map(([key, value]) => `<div class="quote-line"><span>${esc(key.replaceAll('_', ' '))}</span><strong>${esc(Array.isArray(value) ? `${value.length} configured item(s)` : typeof value === 'object' && value !== null ? 'Updated configuration' : value == null ? 'Auto' : String(value))}</strong></div>`).join('');
    confirmModal('Confirm settings update', `<p class="modal-copy">Review the settings being changed. The API validates every submitted value before saving.</p><div class="quote-lines">${summary}</div>`, async () => {
      await api('/api/owner/settings', {method: 'PATCH', body: JSON.stringify({values})});
      closeModal();
      toast(t('saveSuccess'));
      await loadControlPanel();
      if (typeof afterSave === 'function') await afterSave();
    }, 'Save settings', false, true);
  }

  async function saveNovaClubSettings() {
    await saveSettings({nova_club_plans: readClubPlans(), nova_club_net_fee_percent: Number($('#clubNetFeeSetting').value), cashback_enabled: $('#cashbackEnabled').checked, cashback_percent: Number($('#cashbackPercent').value), cashback_min_withdraw: $('#cashbackMinimum').value, club_login_rewards: readClubRewardEditor()});
  }

  function grantNovaClub() {
    const userId = Number($('#clubGrantUser').value), days = Number($('#clubGrantDays').value);
    if (!userId || !days || days < 1 || days > 3650) throw new Error('Enter a valid target user ID and a duration between 1 and 3650 days');
    const key = uuid();
    confirmModal('Grant Nova Club membership', `Grant ${days} days of Nova Club to player ${userId}? The membership will be added to any active subscription.`, async () => {
      const result = await api('/api/owner/nova-club/grant', {method: 'POST', body: JSON.stringify({user_id: userId, days, idempotency_key: key})});
      closeModal();
      toast(result.duplicate ? 'This grant was already applied' : 'Nova Club membership granted');
      $('#clubGrantUser').value = '';
      await loadControlPanel();
    }, 'Grant membership', true);
  }

  async function saveSlotSettings() {
    const minBet = Number($('#slotMinBet').value);
    const maxBet = Number($('#slotMaxBet').value);
    if (!Number.isFinite(minBet) || minBet <= 0) throw new Error('Slot minimum bet must be greater than zero');
    if (!Number.isFinite(maxBet) || maxBet < minBet) throw new Error('Slot maximum bet cannot be lower than minimum bet');
    const ranges = readSlotScoreRanges();
    await saveSettings({slot_enabled: $('#slotEnabled').checked, slot_min_bet: minBet.toFixed(2), slot_max_bet: maxBet.toFixed(2), slot_score_ranges: ranges});
  }

  async function saveLootboxesCatalogue() {
    const boxes = readLootboxCatalogue();
    await saveSettings({lootboxes: boxes});
  }

  async function savePlinkoSettings() {
    const readTable = (id, label) => {
      const values = $$(`#${id} input[data-multiplier-index]`).map(input => Number(input.value));
      if (values.length !== 13 || values.some(value => !Number.isFinite(value) || value < 0 || value > 100000)) throw new Error(`${label} must contain 13 valid non-negative multipliers`);
      return values;
    };
    await saveSettings({
      plinko_enabled: $('#plinkoEnabled').checked,
      plinko_min_bet: $('#plinkoMinBet').value,
      plinko_max_bet: $('#plinkoMaxBet').value,
      plinko_house_edge_percent: Number($('#plinkoHouseEdge').value),
      plinko_low_multipliers: readTable('plinkoLowMultipliers', 'Low-risk table'),
      plinko_medium_multipliers: readTable('plinkoMediumMultipliers', 'Medium-risk table'),
      plinko_high_multipliers: readTable('plinkoHighMultipliers', 'High-risk table'),
    });
  }

  function renderPlinkoMultipliers(id, values) {
    const root = $(`#${id}`);
    if (!root) return;
    root.innerHTML = Array.from({length: 13}, (_, index) => `<label><small>${index + 1}</small><input class="text-input" type="number" min="0" step="0.0001" data-multiplier-index="${index}" value="${esc(values[index] ?? 0)}" aria-label="Bucket ${index + 1} multiplier" /></label>`).join('');
  }

  function renderAuctionBidSteps(steps) {
    const root = $('#auctionBidStepEditor');
    if (!root) return;
    root.innerHTML = (steps || []).map((item, index) => `<div class="auction-step-row"><label><span>From (NOVA)</span><input class="text-input" type="number" min="0" step="0.01" data-auction-min="${index}" value="${esc(item.min ?? 0)}" /></label><label><span>To (blank = no limit)</span><input class="text-input" type="number" min="0" step="0.01" data-auction-max="${index}" value="${item.max == null ? '' : esc(item.max)}" /></label><label><span>Bid increment (NOVA)</span><input class="text-input" type="number" min="0.01" step="0.01" data-auction-step="${index}" value="${esc(item.step ?? 1)}" /></label><button class="danger-button small-button" data-action="remove-auction-range" data-index="${index}" ${steps.length <= 1 ? 'disabled' : ''}>Remove</button></div>`).join('');
  }

  function renderSlotScoreRanges(ranges) {
    const root = $('#slotScoreRangeEditor');
    if (!root) return;
    root.innerHTML = (ranges || []).map((item, index) => {
      const minScore = Number(item.min_score);
      const maxScore = Number(item.max_score);
      const isJackpot = minScore === 64 && maxScore === 64;
      return `<div class="slot-score-row${isJackpot ? ' is-jackpot' : ''}">
        ${isJackpot ? '<span class="slot-jackpot-tag">✦ 777 JACKPOT BAND · SCORE 64 LOCKED</span>' : ''}
        <label><span>From score</span><input class="text-input" type="number" min="1" max="${isJackpot ? 64 : 63}" data-slot-min="${index}" value="${minScore}" ${isJackpot ? 'readonly' : ''} /></label>
        <label><span>To score</span><input class="text-input" type="number" min="1" max="${isJackpot ? 64 : 63}" data-slot-max="${index}" value="${maxScore}" ${isJackpot ? 'readonly' : ''} /></label>
        <label><span>Multiplier (×)</span><input class="text-input" type="number" min="0" max="10" step="0.01" data-slot-multiplier="${index}" value="${Number(item.multiplier)}" /></label>
        <button class="danger-button small-button" data-action="remove-slot-range" data-index="${index}" ${ranges.length <= 2 || isJackpot ? 'disabled' : ''}>Remove</button>
      </div>`;
    }).join('');
  }

  function readSlotScoreRanges() {
    const rows = $$('#slotScoreRangeEditor .slot-score-row');
    const ranges = rows.map(row => {
      const multRaw = Number(row.querySelector('[data-slot-multiplier]').value);
      return {
        min_score: Number(row.querySelector('[data-slot-min]').value),
        max_score: Number(row.querySelector('[data-slot-max]').value),
        multiplier: Number.isFinite(multRaw) ? Math.round(multRaw * 100) / 100 : NaN,
      };
    });
    if (!ranges.length || ranges.some(item => !Number.isInteger(item.min_score) || !Number.isInteger(item.max_score) || item.min_score < 1 || item.max_score > 64 || item.max_score < item.min_score || !Number.isFinite(item.multiplier) || item.multiplier < 0 || item.multiplier > 10)) {
      throw new Error('Check every Slot payout band and multiplier (scores 1–64, multipliers 0–10×)');
    }
    let expected = 1;
    for (const item of ranges) {
      if (item.min_score !== expected) throw new Error('Slot bands must be contiguous with no gaps or overlaps, starting at score 1');
      expected = item.max_score + 1;
    }
    if (expected !== 65) throw new Error('Slot payout bands must end at score 64');
    if (!ranges.some(item => item.min_score === 64 && item.max_score === 64)) {
      throw new Error('Score 64 must remain its own dedicated 777 jackpot band (64–64)');
    }
    return ranges;
  }

  function readAuctionBidSteps() {
    return $$('#auctionBidStepEditor .auction-step-row').map(row => {
      const min = Number(row.querySelector('[data-auction-min]').value);
      const maxRaw = row.querySelector('[data-auction-max]').value.trim();
      const step = Number(row.querySelector('[data-auction-step]').value);
      if (!Number.isFinite(min) || min < 0 || !Number.isFinite(step) || step <= 0 || (maxRaw !== '' && (!Number.isFinite(Number(maxRaw)) || Number(maxRaw) <= min))) throw new Error('Check every bid range and positive increment');
      return {min, max: maxRaw === '' ? null : Number(maxRaw), step};
    });
  }

  function ownerDateLabel(value) {
    if (!value) return 'Not recorded';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return 'Not recorded';
    const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
    const days = Math.floor(seconds / 86400);
    if (days >= 365) return `${Math.floor(days / 365)}y ${Math.floor((days % 365) / 30)}mo`;
    if (days >= 30) return `${Math.floor(days / 30)}mo ${days % 30}d`;
    if (days > 0) return `${days}d ${Math.floor((seconds % 86400) / 3600)}h`;
    return `${Math.floor(seconds / 3600)}h`;
  }

  function ownerDateTime(value) {
    if (!value) return '—';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString();
  }

  function renderOwnerUser(player) {
    state.ownerUser = player;
    const transactions = player.recent_transactions || [];
    const fmtTxTime = row => ownerDateTime(row.at || row.created_at || row.timestamp);
    $('#ownerUserResult').innerHTML = `
      <div class="owner-user-heading"><div><span class="eyebrow">PLAYER PROFILE</span><h3>${esc(player.name || 'Player')}</h3><small>${player.username ? '@' + esc(player.username) + ' · ' : ''}ID ${esc(player.user_id)}</small></div><span class="owner-user-status ${player.ban_status ? 'is-banned' : 'is-active'}">${player.ban_status ? 'BANNED' : 'ACTIVE'}</span></div>
      <div class="owner-user-wallet-address"><small>NOVA WALLET</small><code>${esc(player.wallet_address || '—')}</code></div>
      <div class="owner-user-metrics">
        <div><small>Available balance</small><strong>${fmt(player.available_balance)} <i>NOVA</i></strong></div>
        <div><small>Locked balance</small><strong>${fmt(player.locked_balance)} <i>NOVA</i></strong></div>
        <div><small>Cashback balance</small><strong>${fmt(player.cashback_balance)} <i>NOVA</i></strong></div>
        <div><small>Account age</small><strong>${esc(ownerDateLabel(player.created_at))}</strong><em>Since ${esc(ownerDateTime(player.created_at))}</em></div>
        <div><small>Cards owned</small><strong>${Number(player.card_count || 0).toLocaleString()}</strong></div>
        <div><small>Club expires</small><strong>${esc(ownerDateTime(player.club_expires_at))}</strong></div>
        <div><small>Active listings</small><strong>${Number(player.active_marketplace_listings || 0).toLocaleString()}</strong></div>
        <div><small>Active auctions</small><strong>${Number(player.active_auctions || 0).toLocaleString()}</strong></div>
        <div><small>Active bids</small><strong>${Number(player.active_bids || 0).toLocaleString()}</strong></div>
        <div><small>Pending purchase requests</small><strong>${Number(player.pending_purchase_requests || 0).toLocaleString()}</strong></div>
      </div>
      <div class="owner-balance-adjust"><div class="owner-editor-head"><div><strong>Adjust wallet balances</strong><small>Enter positive values to add or negative values to deduct. Each change is checked and audited by the server.</small></div></div>
        <div class="form-grid">
          <label><span>Available delta (NOVA)</span><input id="ownerAvailableDelta" class="text-input" type="number" step="0.01" value="0.00" /></label>
          <label><span>Locked delta (NOVA)</span><input id="ownerLockedDelta" class="text-input" type="number" step="0.01" value="0.00" /></label>
          <label><span>Cashback delta (NOVA)</span><input id="ownerCashbackDelta" class="text-input" type="number" step="0.01" value="0.00" /></label>
        </div><button class="danger-button small-button" data-action="adjust-owner-user-balance">Review wallet adjustment</button>
      </div>
      <div class="owner-user-transactions"><div class="owner-editor-head"><div><strong>Recent transactions</strong><small>Latest wallet activity · ${transactions.length} shown</small></div></div>
      ${transactions.length ? `<div class="owner-transaction-slider">${transactions.map(row => `<article class="owner-transaction-card"><span>${esc(String(row.type || 'transaction').replaceAll('_', ' ').toUpperCase())}</span><strong>${esc(fmt(row.amount || '0'))} NOVA</strong><small>${esc(fmtTxTime(row))}</small><code>${esc(row.id || row.operation_id || '')}</code></article>`).join('')}</div>` : '<p class="muted-note">No recent transactions recorded.</p>'}</div>`;
  }

  async function lookupOwnerUser() {
    const query = $('#ownerUserQuery').value.trim();
    if (!query) { toast('Enter a Telegram ID or complete Nova wallet address', 'error'); return; }
    $('#ownerUserResult').innerHTML = '<div class="muted-note">Loading player profile securely…</div>';
    try {
      const player = await api(`/api/owner/users/lookup?query=${encodeURIComponent(query)}`);
      renderOwnerUser(player);
    } catch (error) {
      $('#ownerUserResult').innerHTML = `<div class="empty-state"><p>${esc(error.message)}</p></div>`;
      state.ownerUser = null;
      throw error;
    }
  }

  function normalizeSignedNovaDelta(value) {
    const text = String(value ?? '0').trim().replace(/[٬,]/g, '').replace(/[٫]/g, '.');
    if (!/^-?\d+(?:\.\d{1,2})?$/.test(text)) throw new Error('Use a valid signed amount with up to 2 decimals');
    return (Number(text) < 0 ? '-' : '') + Math.abs(Number(text)).toFixed(2);
  }

  function confirmOwnerUserBalanceAdjust() {
    const player = state.ownerUser;
    if (!player) throw new Error('Look up a player first');
    const deltas = {
      available_delta: normalizeSignedNovaDelta($('#ownerAvailableDelta').value || '0'),
      locked_delta: normalizeSignedNovaDelta($('#ownerLockedDelta').value || '0'),
      cashback_delta: normalizeSignedNovaDelta($('#ownerCashbackDelta').value || '0'),
    };
    if (![deltas.available_delta, deltas.locked_delta, deltas.cashback_delta].some(value => Number(value) !== 0)) throw new Error('Enter at least one non-zero balance adjustment');
    const projected = [
      ['Available', Number(player.available_balance) + Number(deltas.available_delta)],
      ['Locked', Number(player.locked_balance) + Number(deltas.locked_delta)],
      ['Cashback', Number(player.cashback_balance) + Number(deltas.cashback_delta)],
    ];
    if (projected.some(([, value]) => value < -0.0000001)) throw new Error('A balance cannot become negative');
    const key = uuid();
    const lines = [
      ['Available', deltas.available_delta], ['Locked', deltas.locked_delta], ['Cashback', deltas.cashback_delta],
    ].filter(([, value]) => Number(value) !== 0).map(([label, value]) => `<div class="quote-line"><span>${label}</span><strong>${Number(value) > 0 ? '+' : ''}${fmt(value)} NOVA</strong></div>`).join('');
    confirmModal('Confirm wallet adjustment', `<p class="modal-copy">This audited adjustment will be applied to player <b>${esc(player.user_id)}</b>. Negative values deduct funds; the server rejects any deduction that would make a balance negative.</p><div class="quote-lines">${lines}</div><p class="muted-note">Projected available: ${fmt(projected[0][1])} · locked: ${fmt(projected[1][1])} · cashback: ${fmt(projected[2][1])} NOVA</p>`, async () => {
      await api('/api/owner/users/balance-adjust', {method: 'POST', body: JSON.stringify({user_id: player.user_id, ...deltas, idempotency_key: key})});
      closeModal();
      toast('Wallet adjustment completed and audited');
      $('#ownerAvailableDelta').value = '0.00';
      $('#ownerLockedDelta').value = '0.00';
      $('#ownerCashbackDelta').value = '0.00';
      await lookupOwnerUser();
      await loadControlPanel();
    }, 'Apply adjustment', true, true);
  }

  async function cleanup() {
    confirmModal('Run housekeeping', 'Expired Marketplace and Auction listings will be reconciled, cards returned where necessary, pending settlements recovered, and old admin logs removed.', async () => {
      const result = await api('/api/owner/cleanup', {method: 'POST'});
      closeModal();
      $('#ownerMessage').textContent = `Marketplace: ${JSON.stringify(result.marketplace)} · Auctions: ${JSON.stringify(result.auctions)} · Admin logs removed: ${result.admin_logs_removed}`;
      toast(t('cleanupDone'));
      await loadControlPanel();
    }, t('confirm'));
  }

  async function createOwnerAirdrop() {
    const code = $('#newDropCode').value.trim(), reward = $('#newDropReward').value.trim(), limit = $('#newDropLimit').value.trim();
    if (!code || !reward) { toast('Enter code and reward', 'error'); return; }
    try {
      await api('/api/owner/airdrops', {method: 'POST', body: JSON.stringify({code, reward, max_uses: limit ? Number(limit) : null})});
      $('#newDropCode').value = '';
      $('#newDropReward').value = '';
      $('#newDropLimit').value = '';
      toast(t('codeCreated'));
      await loadControlPanel();
    } catch (e) { toast(e.message, 'error'); }
  }

  async function treasuryAction(kind) {
    const id = $('#treasuryTarget').value, amount = $('#treasuryAmount').value;
    const treasuryKey = uuid();
    if (kind === 'transfer' && !id) { toast('Enter a target user ID', 'error'); return; }
    if (!amount) { toast('Enter an amount', 'error'); return; }
    confirmModal(kind === 'transfer' ? t('treasuryTransfer') : t('treasuryBurn'), kind === 'transfer' ? `Transfer ${fmt(amount)} NOVA from Treasury to user ${id}?` : `Permanently burn ${fmt(amount)} NOVA from Treasury? This cannot be reversed.`, async () => {
      await api(kind === 'transfer' ? '/api/owner/treasury/transfer' : '/api/owner/treasury/burn', {method: 'POST', body: JSON.stringify(kind === 'transfer' ? {user_id: Number(id), amount, idempotency_key: treasuryKey} : {amount, idempotency_key: treasuryKey})});
      closeModal();
      toast('Treasury operation completed');
      await loadControlPanel();
    }, t('confirm'), kind === 'burn');
  }

  /* ── Explore In Nova v7.7 (Cinematic Music, True Black Hole Lensing & Living Universe) ── */
  const EXPLORE_MODULE_URL = '/static/nova-explore-3d.js?v=20261218-7.7.0';
  const EXPLORE_CACHE_NAME = 'nova-explore-v7.7';
  const EXPLORE_ESTIMATED_TOTAL_BYTES = 20 * 1024 * 1024;
  const EXPLORE_QUALITY_ORDER = ['ultra', 'balanced', 'smooth'];
  let exploreDpadTimer = null;
  let exploreOrientationBound = false;

  function isPortraitViewport() {
    return window.innerHeight > window.innerWidth + 12;
  }

  function updateExploreOrientationGate() {
    const gate = $('#exploreRotateGate');
    if (!gate) return;
    const shouldBlock = state.page === 'explore' && isPortraitViewport();
    gate.classList.toggle('hidden', !shouldBlock);
    if (state.explore.engine) {
      state.explore.engine.setPaused?.(state.page !== 'explore' || shouldBlock);
    }
  }

  async function enterLandscapeLock({userGesture = false} = {}) {
    if (!exploreOrientationBound) {
      exploreOrientationBound = true;
      window.addEventListener('resize', updateExploreOrientationGate, {passive: true});
      window.addEventListener('orientationchange', () => setTimeout(updateExploreOrientationGate, 120), {passive: true});
    }
    try {
      if (userGesture && document.documentElement.requestFullscreen && !document.fullscreenElement) {
        await document.documentElement.requestFullscreen().catch(() => {});
      }
      if (screen.orientation && typeof screen.orientation.lock === 'function') {
        await screen.orientation.lock('landscape').catch(() => {});
      }
    } catch (_) { /* Fallback handled by #exploreRotateGate */ }
    updateExploreOrientationGate();
  }

  function exitLandscapeLock() {
    stopDpadHold();
    try {
      if (screen.orientation && typeof screen.orientation.unlock === 'function') {
        screen.orientation.unlock();
      }
    } catch (_) {}
    const gate = $('#exploreRotateGate');
    gate?.classList.add('hidden');
  }

  function stopDpadHold() {
    if (exploreDpadTimer) {
      clearInterval(exploreDpadTimer);
      exploreDpadTimer = null;
    }
  }

  function updateDioramaCardAnchors(anchors) {
    if (state.explore.view !== 'space' || !anchors) return;
    const vp = $('#exploreSpaceViewport');
    if (!vp) return;
    const w = vp.clientWidth || window.innerWidth;
    const h = vp.clientHeight || window.innerHeight;
    const padX = Math.max(96, Math.min(148, w * 0.14));
    const padTop = Math.max(96, h * 0.24);
    const padBot = Math.max(110, h * 0.22);

    for (const id of ['planet', 'universe', 'market']) {
      const pt = anchors[id];
      const card = $(`.diorama-card[data-card-anchor="${id}"]`);
      if (!pt || !card) continue;
      const x = Math.max(padX, Math.min(w - padX, pt.x));
      const y = Math.max(padTop, Math.min(h - padBot, pt.y));
      card.style.left = `${x.toFixed(1)}px`;
      card.style.top = `${y.toFixed(1)}px`;
    }
  }

  function setExploreProgress(phase, pct, statusText, bytesText = '') {
    const clamped = Math.max(0, Math.min(100, Math.round(pct)));
    if (statusText && $('#exploreLoaderStatus')) $('#exploreLoaderStatus').textContent = statusText;
    if (phase === 'download') {
      if ($('#exploreDownloadBar')) $('#exploreDownloadBar').style.width = `${clamped}%`;
      if ($('#exploreDownloadPct')) $('#exploreDownloadPct').textContent = `${clamped}%`;
      if (bytesText && $('#exploreDownloadBytes')) $('#exploreDownloadBytes').textContent = bytesText;
    } else if (phase === 'compile') {
      if ($('#exploreCompileBar')) $('#exploreCompileBar').style.width = `${clamped}%`;
      if ($('#exploreCompilePct')) $('#exploreCompilePct').textContent = `${clamped}%`;
    }
  }

  async function warmCacheAsset(url, onProgress) {
    let fromCache = false;
    try {
      if ('caches' in window) {
        const cache = await caches.open(EXPLORE_CACHE_NAME);
        const hit = await cache.match(url);
        if (hit) {
          const hitSize = Number(hit.headers.get('content-length') || 0);
          const bytes = hitSize > 0 ? hitSize : (await hit.clone().arrayBuffer()).byteLength;
          onProgress?.(100, bytes);
          fromCache = true;
          return {fromCache, bytes};
        }
        const resp = await fetch(url, {credentials: 'same-origin'});
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const cloneForCache = resp.clone();
        const total = Number(resp.headers.get('content-length') || 0);
        let loaded = 0;
        if (resp.body?.getReader) {
          const reader = resp.body.getReader();
          while (true) {
            const {done, value} = await reader.read();
            if (done) break;
            loaded += value?.byteLength || 0;
            onProgress?.(total > 0 ? Math.min(99, (loaded / total) * 100) : 50, loaded);
          }
        } else {
          const buf = await resp.arrayBuffer();
          loaded = buf.byteLength;
        }
        await cache.put(url, cloneForCache);
        onProgress?.(100, Math.max(loaded, total));
        return {fromCache: false, bytes: Math.max(loaded, total)};
      }
    } catch (_) { /* Fallback cleanly to browser fetch */ }
    onProgress?.(100, 0);
    return {fromCache, bytes: 0};
  }

  async function warmExplorePack(urls, onPackProgress) {
    const list = Array.from(new Set(urls.filter(Boolean)));
    if (!list.length) return;
    const perFileBytes = new Map();
    let doneCount = 0;

    const emit = () => {
      let totalLoaded = 0;
      for (const b of perFileBytes.values()) totalLoaded += b;
      const pctByCount = (doneCount / list.length) * 100;
      const pctByBytes = Math.min(99, (totalLoaded / EXPLORE_ESTIMATED_TOTAL_BYTES) * 100);
      const pct = doneCount >= list.length ? 100 : Math.max(pctByCount * 0.45 + pctByBytes * 0.55, 2);
      const loadedMb = (totalLoaded / (1024 * 1024)).toFixed(1);
      const targetMb = Math.max(totalLoaded, EXPLORE_ESTIMATED_TOTAL_BYTES) / (1024 * 1024);
      onPackProgress?.(pct, `${loadedMb} / ${targetMb.toFixed(0)} MB`);
    };

    const queue = list.slice();
    const workers = Array.from({length: Math.min(4, queue.length)}, async () => {
      while (queue.length) {
        const url = queue.shift();
        await warmCacheAsset(url, (_pct, bytes) => {
          if (bytes > 0) perFileBytes.set(url, bytes);
          emit();
        });
        doneCount++;
        emit();
      }
    });
    await Promise.all(workers);
    onPackProgress?.(100, `${((Array.from(perFileBytes.values()).reduce((a, b) => a + b, 0) || EXPLORE_ESTIMATED_TOTAL_BYTES) / (1024 * 1024)).toFixed(1)} MB`);
  }

  const SPATIAL_CARD_LABELS = {
    'planet-kpi': 'KPI Telemetry',
    'planet-supply': 'Supply',
    'planet-leaders': 'Top 10',
    'universe-hero': 'NOVA / USD',
    'universe-chart': 'NOVA Chart',
    'market-spot': 'Spot USD',
    'market-list': 'All Pairs',
    'coin-detail': 'Coin Chart',
  };

  function syncExploreQualityUi(q) {
    const valid = EXPLORE_QUALITY_ORDER.includes(q) ? q : 'ultra';
    state.explore.quality = valid;
    try { localStorage.setItem('nova-explore-quality', valid); } catch {}
    const btn = $('#exploreQualityBtn');
    const lbl = $('#exploreQualityLabel');
    if (btn) btn.dataset.quality = valid;
    if (lbl) {
      const key = valid === 'ultra' ? 'qualityUltra' : valid === 'balanced' ? 'qualityBalanced' : 'qualitySmooth';
      lbl.textContent = t(key);
    }
  }

  function syncExploreAudioUi(enabled) {
    state.explore.audioEnabled = Boolean(enabled);
    try { localStorage.setItem('nova-explore-audio', state.explore.audioEnabled ? '1' : '0'); } catch {}
    $('#exploreAudioBtn')?.classList.toggle('is-active', state.explore.audioEnabled);
    const pwr = $('#exploreMusicPowerBtn');
    if (pwr) {
      pwr.classList.toggle('is-on', state.explore.audioEnabled);
      pwr.textContent = state.explore.audioEnabled ? 'ON' : 'OFF';
    }
    syncExploreMusicDrawerUi();
  }

  function syncExploreMusicDrawerUi() {
    const idx = Math.max(0, Math.min((state.explore.tracks || []).length - 1, Number(state.explore.trackIndex) || 0));
    const track = state.explore.tracks?.[idx];
    if (track) {
      if ($('#exploreMusicTrackTitle')) $('#exploreMusicTrackTitle').textContent = t(`track${idx}`) || track.title;
      if ($('#exploreMusicTrackSub')) $('#exploreMusicTrackSub').textContent = track.subtitle || '';
    }
    $$('#exploreMusicDrawer .music-track-btn').forEach((btn) => {
      const bi = Number(btn.dataset.track || 0);
      btn.classList.toggle('is-selected', bi === idx);
      btn.classList.toggle('is-playing', bi === idx && state.explore.audioEnabled);
    });
    const volPct = Math.round((Number(state.explore.volume) || 0) * 100);
    const slider = $('#exploreVolumeSlider');
    if (slider && document.activeElement !== slider) slider.value = String(volPct);
    if ($('#exploreVolumeValue')) $('#exploreVolumeValue').textContent = `${volPct}%`;
    $('#exploreReactiveBtn')?.classList.toggle('is-active', Boolean(state.explore.musicReactive));
  }

  function setExploreMusicDrawerOpen(open) {
    state.explore.musicDrawerOpen = Boolean(open);
    $('#exploreMusicDrawer')?.classList.toggle('hidden', !state.explore.musicDrawerOpen);
    if (state.explore.musicDrawerOpen) syncExploreMusicDrawerUi();
  }

  function syncExploreCameraModeUi(mode) {
    const valid = ['orbit', 'tour', 'pilot'].includes(mode) ? mode : 'orbit';
    state.explore.cameraMode = valid;
    $('#exploreTourBtn')?.classList.toggle('is-active', valid === 'tour');
    $('#explorePilotBtn')?.classList.toggle('is-active', valid === 'pilot');
  }

  function setExplorePhotoMode(on) {
    state.explore.photoMode = Boolean(on);
    $('#exploreSpaceViewport')?.classList.toggle('is-photo-mode', state.explore.photoMode);
    document.body.classList.toggle('is-photo-mode', state.explore.photoMode);
    $('#explorePhotoExitBar')?.classList.toggle('hidden', !state.explore.photoMode);
    if (state.explore.photoMode) {
      setExploreMusicDrawerOpen(false);
      hideExploreCoinTooltip();
      hideExploreInfoTooltip();
    }
  }

  function saveExploreSnapshot() {
    const url = state.explore.engine?.captureSnapshot?.();
    if (!url) { toast('Snapshot unavailable right now', 'error'); return; }
    const a = document.createElement('a');
    a.href = url;
    a.download = `nova-explore-v7.7-${Date.now()}.png`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    toast('Snapshot saved');
  }

  function hideExploreInfoTooltip() {
    $('#exploreInfoTooltip')?.classList.add('hidden');
  }

  function showExploreInfoTooltip({ kicker, title, subtitle, stats, screenX, screenY }) {
    const tip = $('#exploreInfoTooltip');
    const vp = $('#exploreSpaceViewport');
    if (!tip || !vp) return;
    hideExploreCoinTooltip();
    const w = vp.clientWidth || window.innerWidth;
    const h = vp.clientHeight || window.innerHeight;
    const x = Math.max(120, Math.min(w - 120, Number(screenX) || w * 0.5));
    const y = Math.max(130, Math.min(h - 90, Number(screenY) || h * 0.5));
    tip.style.left = `${x.toFixed(1)}px`;
    tip.style.top = `${y.toFixed(1)}px`;
    if ($('#exploreInfoTipKicker')) $('#exploreInfoTipKicker').textContent = kicker || 'COSMIC INFO';
    if ($('#exploreInfoTipTitle')) $('#exploreInfoTipTitle').textContent = title || 'Nova';
    if ($('#exploreInfoTipSub')) $('#exploreInfoTipSub').textContent = subtitle || '';
    const statsEl = $('#exploreInfoTipStats');
    if (statsEl) {
      const items = Array.isArray(stats) ? stats.filter(Boolean) : [];
      statsEl.innerHTML = items.map(s => `<span class="info-tip-chip">${esc(s)}</span>`).join('');
    }
    tip.classList.remove('hidden');
    state.explore.engine?.playUiTone?.('tap');
  }

  function hideExploreCoinTooltip() {
    state.explore.coinTipSymbol = null;
    $('#exploreCoinTooltip')?.classList.add('hidden');
  }

  async function showExploreCoinTooltip(info) {
    const tip = $('#exploreCoinTooltip');
    const vp = $('#exploreSpaceViewport');
    if (!tip || !vp || !info?.symbol) return;
    const sym = String(info.symbol).toUpperCase();
    state.explore.coinTipSymbol = sym;
    const w = vp.clientWidth || window.innerWidth;
    const h = vp.clientHeight || window.innerHeight;
    const x = Math.max(115, Math.min(w - 115, Number(info.screenX) || w * 0.5));
    const y = Math.max(125, Math.min(h - 90, Number(info.screenY) || h * 0.5));
    tip.style.left = `${x.toFixed(1)}px`;
    tip.style.top = `${y.toFixed(1)}px`;

    const symEl = $('#exploreCoinTipSym');
    const priceEl = $('#exploreCoinTipPrice');
    const chgEl = $('#exploreCoinTipChange');
    if (symEl) symEl.textContent = `${sym} / USD`;
    if (priceEl) priceEl.textContent = '…';
    if (chgEl) { chgEl.className = 'chart-delta-pill'; chgEl.textContent = '—'; }
    tip.classList.remove('hidden');

    const renderValues = (price, pct) => {
      if (state.explore.coinTipSymbol !== sym) return;
      if (priceEl) priceEl.textContent = formatUsdPrice(price, sym === 'NOVA' ? {decimals: 4} : {});
      if (chgEl) {
        const p = Number(pct || 0);
        chgEl.className = `chart-delta-pill ${p >= 0 ? 'up' : 'down'}`;
        chgEl.textContent = `${p >= 0 ? '+' : ''}${p.toFixed(2)}%`;
      }
    };

    try {
      if (sym === 'NOVA') {
        if (!state.explore.novaData) {
          state.explore.novaData = await api('/api/explore/nova-price?range=1h');
        }
        renderValues(state.explore.novaData.current_price, state.explore.novaData.change_percent);
        return;
      }
      if (!state.explore.marketData) {
        state.explore.marketData = await api('/api/explore/market/overview');
      }
      const md = state.explore.marketData;
      const coin = md?.spotlight?.[sym] || (md?.coins || []).find(c => String(c.symbol || '').toUpperCase() === sym);
      if (coin) {
        renderValues(coin.price, coin.change_percent);
      } else {
        const kl = await api(`/api/explore/market/klines?symbol=${encodeURIComponent(sym)}&interval=1h`);
        renderValues(kl.current_price, kl.change_percent);
      }
    } catch (_) {
      if (priceEl && state.explore.coinTipSymbol === sym) priceEl.textContent = '—';
    }
  }

  function renderMinimizedDock() {
    const dock = $('#exploreMinimizedDock');
    if (!dock) return;
    const minCards = $$('#exploreSpatialDeck .spatial-card.is-minimized').filter(card => {
      const panel = card.closest('.explore-sub-panel');
      return panel && !panel.classList.contains('hidden');
    });
    dock.innerHTML = minCards.map(card => {
      const id = card.dataset.spatialCard || '';
      const label = SPATIAL_CARD_LABELS[id] || id;
      return `<button type="button" class="minimized-pill" data-action="spatial-restore" data-card-id="${esc(id)}"><i>↗</i><span>${esc(label)}</span></button>`;
    }).join('');
  }

  function minimizeSpatialCard(card) {
    if (!card) return;
    card.classList.add('is-minimized');
    card.classList.remove('is-restoring');
    state.explore.engine?.playUiTone?.('tap');
    renderMinimizedDock();
  }

  function restoreSpatialCard(cardId) {
    const card = $(`#exploreSpatialDeck .spatial-card[data-spatial-card="${cardId}"]`);
    if (!card) return;
    card.classList.remove('is-minimized', 'is-restoring');
    void card.offsetWidth;
    card.classList.add('is-restoring');
    state.explore.engine?.playUiTone?.('tap');
    renderMinimizedDock();
  }

  function initSpatialCards() {
    if (state.explore.spatialBound) return;
    const deck = $('#exploreSpatialDeck');
    const viewport = $('#exploreSpaceViewport');
    if (!deck || !viewport) return;
    state.explore.spatialBound = true;

    let activeCard = null;
    let resizeCard = null;
    let pointerId = null;
    let startX = 0;
    let startY = 0;
    let baseDx = 0;
    let baseDy = 0;
    let baseW = 0;
    let baseH = 0;

    deck.addEventListener('pointerdown', (e) => {
      const resizeHandle = e.target.closest('.spatial-resize-handle');
      if (resizeHandle) {
        const card = resizeHandle.closest('.spatial-card');
        if (!card) return;
        e.preventDefault();
        e.stopPropagation();
        const rect = card.getBoundingClientRect();
        resizeCard = card;
        pointerId = e.pointerId;
        startX = e.clientX;
        startY = e.clientY;
        baseW = rect.width;
        baseH = rect.height;
        card.classList.add('is-resizing', 'is-custom-sized');
        try { resizeHandle.setPointerCapture?.(e.pointerId); } catch {}
        return;
      }

      const handle = e.target.closest('.spatial-drag-handle');
      if (!handle || e.target.closest('button, a, input, select')) return;
      const card = handle.closest('.spatial-card');
      if (!card) return;
      e.preventDefault();
      e.stopPropagation();
      activeCard = card;
      pointerId = e.pointerId;
      startX = e.clientX;
      startY = e.clientY;
      baseDx = Number(card.dataset.dx || 0);
      baseDy = Number(card.dataset.dy || 0);
      card.classList.add('is-dragging');
      try { handle.setPointerCapture?.(e.pointerId); } catch {}
    });

    window.addEventListener('pointermove', (e) => {
      if (e.pointerId !== pointerId) return;
      if (resizeCard) {
        const maxW = Math.max(260, viewport.clientWidth - 28);
        const maxH = Math.max(220, viewport.clientHeight - 130);
        const nextW = Math.max(220, Math.min(maxW, baseW + (e.clientX - startX)));
        const nextH = Math.max(120, Math.min(maxH, baseH + (e.clientY - startY)));
        resizeCard.style.width = `${Math.round(nextW)}px`;
        resizeCard.style.height = `${Math.round(nextH)}px`;
        return;
      }
      if (!activeCard) return;
      const maxX = Math.max(90, viewport.clientWidth * 0.42);
      const maxY = Math.max(120, viewport.clientHeight * 0.45);
      const dx = Math.max(-maxX, Math.min(maxX, baseDx + (e.clientX - startX)));
      const dy = Math.max(-maxY, Math.min(maxY, baseDy + (e.clientY - startY)));
      activeCard.dataset.dx = String(Math.round(dx));
      activeCard.dataset.dy = String(Math.round(dy));
      activeCard.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;
    }, {passive: true});

    const stopDrag = (e) => {
      if (pointerId !== null && e.pointerId !== pointerId) return;
      if (activeCard) activeCard.classList.remove('is-dragging');
      if (resizeCard) resizeCard.classList.remove('is-resizing');
      activeCard = null;
      resizeCard = null;
      pointerId = null;
    };
    window.addEventListener('pointerup', stopDrag, {passive: true});
    window.addEventListener('pointercancel', stopDrag, {passive: true});
  }

  function triggerStaggerCards(panelSelector) {
    const cards = $$(`${panelSelector} .spatial-card`);
    cards.forEach((card) => {
      card.classList.remove('is-stagger-in');
      void card.offsetWidth;
      card.classList.add('is-stagger-in');
    });
  }

  function resetSpatialLayout() {
    $$('#exploreSpatialDeck .spatial-card').forEach((card) => {
      card.dataset.dx = '0';
      card.dataset.dy = '0';
      card.style.transform = '';
      card.style.width = '';
      card.style.height = '';
      card.classList.remove('is-collapsed', 'is-minimized', 'is-custom-sized', 'is-restoring');
      const btn = card.querySelector('[data-action="spatial-collapse"]');
      if (btn) btn.textContent = '–';
    });
    renderMinimizedDock();
  }

  function setExploreHudHidden(hidden) {
    state.explore.hudHidden = Boolean(hidden);
    $('#exploreSubView')?.classList.toggle('hud-hidden', state.explore.hudHidden);
    $('#exploreHudToggleBtn')?.classList.toggle('is-active', state.explore.hudHidden);
  }

  function triggerExploreFlyIn(targetId) {
    if (!targetId) return;
    if (state.explore.engine?.focusTarget) {
      state.explore.engine.focusTarget(targetId, true);
    } else {
      openExploreTarget(targetId);
    }
  }

  async function enterExplorePage() {
    initSpatialCards();
    syncExploreQualityUi(state.explore.quality);
    syncExploreAudioUi(state.explore.audioEnabled);
    syncExploreCameraModeUi(state.explore.cameraMode || 'orbit');
    setExplorePhotoMode(false);
    setExploreMusicDrawerOpen(false);
    hideExploreCoinTooltip();
    hideExploreInfoTooltip();
    setExploreSubView('space');
    $('#exploreSwipeHint')?.classList.remove('is-hidden');
    await enterLandscapeLock({userGesture: false});
    const blocked = isPortraitViewport();
    if (state.explore.engine) {
      state.explore.engine.returnToSpace?.();
      state.explore.engine.setPaused?.(blocked);
      return;
    }
    if (state.explore.loading) return;
    state.explore.loading = true;
    const loader = $('#exploreLoader');
    loader?.classList.remove('hidden');
    setExploreProgress('download', 4, t('downloadingAssets'), '0 / 22 MB');
    setExploreProgress('compile', 0);

    try {
      await warmCacheAsset(EXPLORE_MODULE_URL);
      const mod = await import(EXPLORE_MODULE_URL);
      if (Array.isArray(mod?.EXPLORE_TRACKS) && mod.EXPLORE_TRACKS.length) {
        state.explore.tracks = mod.EXPLORE_TRACKS;
        syncExploreMusicDrawerUi();
      }
      const manifest = Array.isArray(mod?.EXPLORE_ASSET_MANIFEST) ? mod.EXPLORE_ASSET_MANIFEST : [EXPLORE_MODULE_URL];
      await warmExplorePack(manifest, (pct, bytesText) => setExploreProgress('download', pct, t('downloadingAssets'), bytesText));

      setExploreProgress('compile', 6, t('compilingShaders'));
      const canvas = $('#exploreSpaceCanvas');
      if (!canvas || typeof mod?.initNovaExplore3D !== 'function') throw new Error('3D Cockpit module unavailable');

      const engine = mod.initNovaExplore3D({
        canvas,
        initialQuality: state.explore.quality || 'ultra',
        initialTrack: state.explore.trackIndex || 0,
        initialVolume: state.explore.volume ?? 0.65,
        onAnchorsUpdate: updateDioramaCardAnchors,
        onSelectTarget: targetId => openExploreTarget(targetId),
        onFirstInteract: () => $('#exploreSwipeHint')?.classList.add('is-hidden'),
        onModeChange: wide => $('#explore360Btn')?.classList.toggle('is-active', Boolean(wide)),
        onInspectCoin: info => { hideExploreInfoTooltip(); showExploreCoinTooltip(info); },
        onInspectLandmark: info => showExploreInfoTooltip({
          kicker: 'ISS ORBITAL MODULE',
          title: info.title,
          subtitle: info.subtitle,
          stats: Array.isArray(info.stats) ? info.stats : (info.stats ? [String(info.stats)] : []),
          screenX: info.screenX,
          screenY: info.screenY,
        }),
        onInspectTrophy: info => showExploreInfoTooltip({
          kicker: `TOP #${info.rank} PIONEER`,
          title: info.name || `Rank #${info.rank}`,
          subtitle: 'Orbital wealth champion orbiting Nova Planet',
          stats: [`${fmt(info.value || 0)} NOVA`],
          screenX: info.screenX,
          screenY: info.screenY,
        }),
        onQualityChange: q => syncExploreQualityUi(q),
        onTrackChange: idx => {
          state.explore.trackIndex = Number(idx) || 0;
          try { localStorage.setItem('nova-explore-track', String(state.explore.trackIndex)); } catch {}
          syncExploreMusicDrawerUi();
        },
        onCameraModeChange: mode => syncExploreCameraModeUi(mode),
      });
      if (!engine) throw new Error('WebGL context could not be created on this device');

      await engine.compileShaders(pct => setExploreProgress('compile', pct, t('compilingShaders')));
      engine.setMusicReactive?.(state.explore.musicReactive);
      engine.setVolume?.(state.explore.volume);
      if (state.explore.audioEnabled) engine.setAudioEnabled?.(true);
      state.explore.engine = engine;
      state.explore.loaded = true;
      loader?.classList.add('hidden');
      engine.setPaused?.(state.page !== 'explore' || isPortraitViewport());
      // Prime live 3D economy visuals quietly in the background
      api('/api/explore/planet-stats').then((d) => {
        state.explore.planetStats = d;
        engine.setEconomyActivity?.({ wallets: d?.economy?.wallets, topPlayers: d?.leaderboards?.wealth });
      }).catch(() => {});
      api('/api/explore/market/overview').then((d) => {
        state.explore.marketData = d;
        const rows = Object.values(d?.spotlight || {});
        const sample = rows.length ? rows : (d?.coins || []).slice(0, 8);
        if (sample.length) {
          const avg = sample.reduce((a, c) => a + Number(c.change_percent || 0), 0) / sample.length;
          engine.setMarketSentiment?.(avg);
        }
      }).catch(() => {});
    } catch (err) {
      loader?.classList.add('hidden');
      toast(err.message || 'Unable to launch 3D Cockpit', 'error');
    } finally {
      state.explore.loading = false;
    }
  }

  function leaveExplorePage() {
    setExplorePhotoMode(false);
    setExploreMusicDrawerOpen(false);
    hideExploreInfoTooltip();
    exitLandscapeLock();
    state.explore.engine?.setPaused?.(true);
  }

  function setExploreSubView(view) {
    state.explore.view = view;
    const isSpace = view === 'space';
    $('#exploreSpaceViewport')?.classList.toggle('is-destination', !isSpace);
    $('#exploreSubView')?.classList.toggle('hidden', isSpace);
    $('#explorePlanetView')?.classList.toggle('hidden', view !== 'planet');
    $('#exploreUniverseView')?.classList.toggle('hidden', view !== 'universe');
    $('#exploreMarketView')?.classList.toggle('hidden', view !== 'market');
    $('#exploreCoinDetailView')?.classList.toggle('hidden', view !== 'coin');

    const hintEl = $('#exploreGestureHint');
    if (hintEl) hintEl.textContent = isSpace ? t('exploreDragHint') : t('exploreOrbitalHint');

    const badgeMap = {
      planet: '◉ ORBITAL STATION',
      universe: '✦ COIN SANCTUARY · USD',
      market: '◎ EVENT HORIZON',
      coin: `◎ ${(state.explore.coinSymbol || 'COIN')} / USD`,
    };
    if ($('#exploreSubViewBadge') && badgeMap[view]) $('#exploreSubViewBadge').textContent = badgeMap[view];

    hideExploreCoinTooltip();
    hideExploreInfoTooltip();
    if (isSpace) {
      setExploreHudHidden(false);
      state.explore.engine?.returnToSpace?.();
    } else {
      setExploreHudHidden(false);
      const panelMap = {
        planet: '#explorePlanetView',
        universe: '#exploreUniverseView',
        market: '#exploreMarketView',
        coin: '#exploreCoinDetailView',
      };
      if (panelMap[view]) triggerStaggerCards(panelMap[view]);
    }
    renderMinimizedDock();
    if (state.page === 'explore') {
      state.explore.engine?.setPaused?.(false);
    }
  }

  async function openExploreTarget(targetId) {
    if (targetId === 'planet') {
      setExploreSubView('planet');
      await loadExplorePlanetStats();
    } else if (targetId === 'universe') {
      setExploreSubView('universe');
      await loadNovaUsdSeries(state.explore.novaRange || '1h');
    } else if (targetId === 'market') {
      setExploreSubView('market');
      await loadExploreMarketOverview();
    }
  }

  function formatUsdPrice(val, {decimals = null} = {}) {
    const num = Number(val);
    if (!Number.isFinite(num)) return '$0.00';
    if (decimals != null) return `$${num.toFixed(decimals)}`;
    if (num >= 1000) return `$${num.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
    if (num >= 1) return `$${num.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 4})}`;
    if (num >= 0.01) return `$${num.toFixed(4)}`;
    return `$${num.toFixed(6)}`;
  }

  function formatChartTime(ts, showDate = false) {
    const d = new Date(ts);
    if (Number.isNaN(d.getTime())) return '—';
    const hm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    if (!showDate) return hm;
    return `${String(d.getMonth() + 1).padStart(2, '0')}/${String(d.getDate()).padStart(2, '0')} ${hm}`;
  }

  function mountExchangeChart(chartKey, canvasId, inspectId, points, opts = {}) {
    const canvas = $(`#${canvasId}`);
    const inspectEl = $(`#${inspectId}`);
    if (!canvas) return;
    const pts = Array.isArray(points) ? points.filter(p => Number.isFinite(Number(p.price ?? p.close))) : [];
    const existing = state.explore.charts[chartKey];
    const decimals = opts.decimals ?? null;
    const accent = opts.accent || '#4fe3e8';
    const secondary = opts.secondary || '#a18aff';

    const chartState = existing && existing.canvas === canvas ? existing : {
      canvas,
      pts: [],
      zoom: 1,
      pan: 0, // 0..1 normalized window offset from left
      hoverIdx: null,
      decimals,
      accent,
      secondary,
      defaultHint: 'Touch & drag chart to inspect time & price · Pinch/scroll to zoom',
      bound: false,
    };
    chartState.pts = pts;
    chartState.decimals = decimals;
    chartState.accent = accent;
    chartState.secondary = secondary;
    if (opts.resetZoom || !existing) {
      chartState.zoom = 1;
      chartState.pan = 0;
      chartState.hoverIdx = null;
    }
    state.explore.charts[chartKey] = chartState;
    if (inspectEl && chartState.hoverIdx == null) inspectEl.textContent = chartState.defaultHint;

    function getWindow() {
      const total = chartState.pts.length;
      if (total <= 2) return {start: 0, end: total, slice: chartState.pts};
      const visibleCount = Math.max(8, Math.round(total / chartState.zoom));
      const maxStart = Math.max(0, total - visibleCount);
      const start = Math.max(0, Math.min(maxStart, Math.round(chartState.pan * maxStart)));
      const end = Math.min(total, start + visibleCount);
      return {start, end, slice: chartState.pts.slice(start, end)};
    }

    function draw() {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const cw = Math.max(1, Math.round(rect.width * dpr));
      const ch = Math.max(1, Math.round(rect.height * dpr));
      if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const W = rect.width, H = rect.height;
      ctx.clearRect(0, 0, W, H);
      const {slice} = getWindow();
      if (!slice.length) {
        ctx.fillStyle = '#9aa7d4';
        ctx.font = '12px Manrope, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText('No market points available', W * 0.5, H * 0.5);
        return;
      }

      const padL = 10, padR = 66, padT = 16, padB = 24;
      const plotW = Math.max(40, W - padL - padR);
      const plotH = Math.max(40, H - padT - padB);
      const vals = slice.map(p => Number(p.price ?? p.close));
      const rawMin = Math.min(...vals);
      const rawMax = Math.max(...vals);
      const padSpan = Math.max((rawMax - rawMin) * 0.12, rawMax * 0.0005, 0.0001);
      const yMin = Math.max(0, rawMin - padSpan);
      const yMax = rawMax + padSpan;
      const ySpan = Math.max(0.000001, yMax - yMin);

      // Grid lines & right-axis USD price labels
      ctx.strokeStyle = 'rgba(176, 194, 255, 0.10)';
      ctx.lineWidth = 1;
      ctx.font = '10px Manrope, sans-serif';
      ctx.fillStyle = 'rgba(184, 196, 234, 0.78)';
      ctx.textAlign = 'left';
      for (let i = 0; i <= 4; i++) {
        const ratio = i / 4;
        const gy = padT + ratio * plotH;
        const priceTick = yMax - ratio * ySpan;
        ctx.beginPath();
        ctx.setLineDash([3, 4]);
        ctx.moveTo(padL, gy);
        ctx.lineTo(padL + plotW, gy);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillText(formatUsdPrice(priceTick, {decimals: chartState.decimals}), padL + plotW + 6, gy + 3);
      }

      const coords = slice.map((p, idx) => {
        const v = Number(p.price ?? p.close);
        const x = padL + (idx / Math.max(1, slice.length - 1)) * plotW;
        const y = padT + (1 - (v - yMin) / ySpan) * plotH;
        return {x, y, pt: p, price: v};
      });

      // Area gradient fill
      const areaGrad = ctx.createLinearGradient(0, padT, 0, padT + plotH);
      areaGrad.addColorStop(0, `${chartState.accent}55`);
      areaGrad.addColorStop(0.65, `${chartState.secondary}18`);
      areaGrad.addColorStop(1, `${chartState.accent}00`);
      ctx.beginPath();
      ctx.moveTo(coords[0].x, padT + plotH);
      for (const c of coords) ctx.lineTo(c.x, c.y);
      ctx.lineTo(coords[coords.length - 1].x, padT + plotH);
      ctx.closePath();
      ctx.fillStyle = areaGrad;
      ctx.fill();

      // Main glowing line
      const lineGrad = ctx.createLinearGradient(padL, 0, padL + plotW, 0);
      lineGrad.addColorStop(0, chartState.secondary);
      lineGrad.addColorStop(0.6, chartState.accent);
      lineGrad.addColorStop(1, '#ffffff');
      ctx.beginPath();
      coords.forEach((c, idx) => {
        if (idx === 0) ctx.moveTo(c.x, c.y);
        else ctx.lineTo(c.x, c.y);
      });
      ctx.strokeStyle = lineGrad;
      ctx.lineWidth = 2.2;
      ctx.lineJoin = 'round';
      ctx.stroke();

      // Bottom time axis labels
      const showDate = (slice[slice.length - 1].ts - slice[0].ts) > 1000 * 3600 * 14;
      ctx.fillStyle = 'rgba(184, 196, 234, 0.72)';
      ctx.textAlign = 'center';
      [0, 0.5, 1].forEach(r => {
        const idx = Math.min(coords.length - 1, Math.round(r * (coords.length - 1)));
        const tx = Math.max(padL + 18, Math.min(padL + plotW - 18, coords[idx].x));
        ctx.fillText(formatChartTime(coords[idx].pt.ts, showDate), tx, H - 6);
      });

      // Active crosshair scrub reticle
      const hIdx = chartState.hoverIdx != null ? Math.max(0, Math.min(coords.length - 1, chartState.hoverIdx)) : null;
      if (hIdx != null && coords[hIdx]) {
        const hc = coords[hIdx];
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.36)';
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(hc.x, padT);
        ctx.lineTo(hc.x, padT + plotH);
        ctx.moveTo(padL, hc.y);
        ctx.lineTo(padL + plotW, hc.y);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.fillStyle = `${chartState.accent}55`;
        ctx.beginPath();
        ctx.arc(hc.x, hc.y, 7, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(hc.x, hc.y, 3.2, 0, Math.PI * 2);
        ctx.fill();

        if (inspectEl) {
          inspectEl.textContent = `${formatChartTime(hc.pt.ts, true)} · ${formatUsdPrice(hc.price, {decimals: chartState.decimals})}`;
        }
      } else {
        const lastC = coords[coords.length - 1];
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(lastC.x, lastC.y, 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    chartState.draw = draw;

    if (!chartState.bound) {
      chartState.bound = true;
      const pointers = new Map();
      let pinchStartDist = 0;
      let pinchStartZoom = 1;
      let lastTouchX = 0;

      const scrubAtClientX = (clientX) => {
        const rect = canvas.getBoundingClientRect();
        const plotW = Math.max(40, rect.width - 76);
        const rel = Math.max(0, Math.min(1, (clientX - rect.left - 10) / plotW));
        const {slice} = getWindow();
        if (!slice.length) return;
        chartState.hoverIdx = Math.round(rel * (slice.length - 1));
        draw();
      };

      canvas.addEventListener('pointerdown', (e) => {
        pointers.set(e.pointerId, {x: e.clientX, y: e.clientY});
        lastTouchX = e.clientX;
        try { canvas.setPointerCapture?.(e.pointerId); } catch {}
        if (pointers.size === 2) {
          const pts2 = Array.from(pointers.values());
          pinchStartDist = Math.hypot(pts2[0].x - pts2[1].x, pts2[0].y - pts2[1].y);
          pinchStartZoom = chartState.zoom;
        } else if (pointers.size === 1) {
          scrubAtClientX(e.clientX);
        }
      });

      canvas.addEventListener('pointermove', (e) => {
        if (pointers.has(e.pointerId)) pointers.set(e.pointerId, {x: e.clientX, y: e.clientY});
        if (pointers.size === 2) {
          const pts2 = Array.from(pointers.values());
          const d = Math.hypot(pts2[0].x - pts2[1].x, pts2[0].y - pts2[1].y);
          if (pinchStartDist > 10) {
            chartState.zoom = Math.max(1, Math.min(8, pinchStartZoom * (d / pinchStartDist)));
            draw();
          }
          return;
        }
        if (pointers.size === 1) {
          const dx = e.clientX - lastTouchX;
          lastTouchX = e.clientX;
          if (chartState.zoom > 1.05 && Math.abs(dx) > 1.5 && e.pointerType === 'touch') {
            chartState.pan = Math.max(0, Math.min(1, chartState.pan - dx / Math.max(120, canvas.clientWidth)));
          }
          scrubAtClientX(e.clientX);
        } else if (e.pointerType === 'mouse') {
          scrubAtClientX(e.clientX);
        }
      });

      const release = (e) => { pointers.delete(e.pointerId); };
      canvas.addEventListener('pointerup', release);
      canvas.addEventListener('pointercancel', release);
      canvas.addEventListener('pointerleave', () => {
        if (pointers.size === 0) {
          chartState.hoverIdx = null;
          if (inspectEl) inspectEl.textContent = chartState.defaultHint;
          draw();
        }
      });
      canvas.addEventListener('wheel', (e) => {
        e.preventDefault();
        const factor = e.deltaY < 0 ? 1.18 : 0.85;
        chartState.zoom = Math.max(1, Math.min(8, chartState.zoom * factor));
        draw();
      }, {passive: false});
      window.addEventListener('resize', () => {
        if (state.page === 'explore') chartState.draw?.();
      }, {passive: true});
    }

    draw();
  }

  function zoomExploreChart(chartKey, dir) {
    const ch = state.explore.charts[chartKey];
    if (!ch) return;
    if (dir === 'reset') { ch.zoom = 1; ch.pan = 0; ch.hoverIdx = null; }
    else if (dir === 'in') ch.zoom = Math.min(8, ch.zoom * 1.45);
    else if (dir === 'out') ch.zoom = Math.max(1, ch.zoom / 1.45);
    ch.draw?.();
  }

  async function loadExplorePlanetStats() {
    if ($('#explorePlanetMetrics')) $('#explorePlanetMetrics').innerHTML = `<div class="loading-line" style="grid-column:1/-1">${esc(t('loading'))}</div>`;
    try {
      const data = await api('/api/explore/planet-stats');
      state.explore.planetStats = data;
      const eco = data.economy || {};
      const avail = Number(eco.available_supply || 0);
      const locked = Number(eco.locked_supply || 0);
      const circ = Math.max(0.01, Number(eco.circulating_supply || (avail + locked)));
      const availPct = Math.min(100, (avail / circ) * 100);
      const lockedPct = Math.min(100, (locked / circ) * 100);

      if ($('#explorePlanetMetrics')) {
        $('#explorePlanetMetrics').innerHTML = [
          ['ACTIVE WALLETS', Number(eco.wallets || 0).toLocaleString()],
          ['CIRCULATING NOVA', `${fmt(circ)} NOVA`],
          ['TREASURY RESERVE', `${fmt(eco.treasury_balance || 0)} NOVA`],
          ['MARKET + AUCTIONS', `${Number(eco.active_marketplace || 0)} · ${Number(eco.active_auctions || 0)}`],
        ].map(([lbl, val]) => `<div class="explore-kpi-card"><small>${esc(lbl)}</small><strong>${esc(val)}</strong></div>`).join('');
      }
      if ($('#exploreSupplyRatio')) $('#exploreSupplyRatio').textContent = `${availPct.toFixed(1)}% Liquid`;
      if ($('#exploreSupplyChart')) {
        $('#exploreSupplyChart').innerHTML = `
          <div class="explore-supply-row">
            <div class="explore-supply-row-head"><span>Available supply</span><strong>${fmt(avail)} NOVA</strong></div>
            <div class="explore-supply-track"><div class="explore-supply-bar" style="width:${availPct.toFixed(1)}%"></div></div>
          </div>
          <div class="explore-supply-row">
            <div class="explore-supply-row-head"><span>Locked in orders/bids</span><strong>${fmt(locked)} NOVA</strong></div>
            <div class="explore-supply-track"><div class="explore-supply-bar" style="width:${lockedPct.toFixed(1)}%;background:linear-gradient(90deg,var(--gold),var(--rose))"></div></div>
          </div>`;
      }
      renderExplorePlanetLeaders(state.explore.planetKind || 'wealth');
      state.explore.engine?.setEconomyActivity?.({
        wallets: eco.wallets,
        topPlayers: data?.leaderboards?.wealth,
      });
    } catch (e) {
      if ($('#explorePlanetMetrics')) $('#explorePlanetMetrics').innerHTML = `<div class="empty-state" style="grid-column:1/-1"><p>${esc(e.message)}</p></div>`;
    }
  }

  function renderExplorePlanetLeaders(kind) {
    state.explore.planetKind = kind;
    $$('.explore-planet-tabs button').forEach(b => b.classList.toggle('active', b.dataset.kind === kind));
    const list = state.explore.planetStats?.leaderboards?.[kind] || [];
    const root = $('#explorePlanetLeaders');
    if (!root) return;
    if (!list.length) {
      root.innerHTML = `<div class="empty-state"><p>${esc(t('noResults'))}</p></div>`;
      return;
    }
    const maxVal = Math.max(1, ...list.map(i => Number(i.value || 0)));
    root.innerHTML = list.map((item, idx) => {
      const val = Number(item.value || 0);
      const pct = Math.max(6, Math.min(100, (val / maxVal) * 100));
      const valText = kind === 'cards' ? `${val.toLocaleString()} cards` : `${fmt(val)} NOVA`;
      return `
        <div class="explore-leader-item">
          <div class="explore-leader-top">
            <span><strong>#${idx + 1} ${esc(item.name || 'Player')}</strong> <small style="color:var(--muted)">ID ${esc(item.user_id)}</small></span>
            <strong style="color:var(--cyan)">${esc(valText)}</strong>
          </div>
          <div class="explore-leader-track"><div class="explore-leader-fill" style="width:${pct.toFixed(1)}%"></div></div>
        </div>`;
    }).join('');
  }

  async function loadNovaUsdSeries(range = '1h') {
    state.explore.novaRange = range;
    $$('#novaUsdRanges button').forEach(b => b.classList.toggle('active', b.dataset.range === range));
    try {
      const data = await api(`/api/explore/nova-price?range=${encodeURIComponent(range)}`);
      state.explore.novaData = data;
      const pct = Number(data.change_percent || 0);
      if ($('#novaUsdCurrent')) $('#novaUsdCurrent').textContent = `$${Number(data.current_price || 0).toFixed(4)}`;
      if ($('#novaUsdBoundsText')) $('#novaUsdBoundsText').textContent = `Bounds: $${Number(data.min_usd || 0).toFixed(4)} – $${Number(data.max_usd || 0).toFixed(4)}`;
      if ($('#novaUsdChangeBadge')) {
        $('#novaUsdChangeBadge').className = `chart-delta-pill ${pct >= 0 ? 'up' : 'down'}`;
        $('#novaUsdChangeBadge').textContent = `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`;
      }
      if ($('#novaUsdStatsGrid')) {
        $('#novaUsdStatsGrid').innerHTML = [
          ['24H HIGH', `$${Number(data.high_24h || 0).toFixed(4)}`],
          ['24H LOW', `$${Number(data.low_24h || 0).toFixed(4)}`],
          ['SIM FLOOR', `$${Number(data.min_usd || 0).toFixed(4)}`],
          ['SIM CEILING', `$${Number(data.max_usd || 0).toFixed(4)}`],
        ].map(([k, v]) => `<div><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join('');
      }
      mountExchangeChart('nova', 'novaUsdChartCanvas', 'novaUsdInspect', data.points || [], {
        decimals: 4,
        accent: pct >= 0 ? '#4fe3e8' : '#ff7e92',
        secondary: '#a18aff',
        resetZoom: true,
      });
      state.explore.engine?.setCandlestickData?.(data.points || []);
    } catch (e) { toast(e.message, 'error'); }
  }

  function renderSparklineSvg(points, positive) {
    const vals = (points || []).map(Number).filter(Number.isFinite);
    if (vals.length < 2) return '';
    const min = Math.min(...vals), max = Math.max(...vals);
    const span = Math.max(1e-9, max - min);
    const W = 180, H = 42, pad = 4;
    const coords = vals.map((v, i) => {
      const x = (i / (vals.length - 1)) * W;
      const y = H - pad - ((v - min) / span) * (H - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const stroke = positive ? '#64e3b5' : '#ff7e92';
    return `<svg class="explore-spark-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><polyline fill="none" stroke="${stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${coords.join(' ')}"/></svg>`;
  }

  function renderExploreMarketCoins() {
    const data = state.explore.marketData;
    const featuredEl = $('#exploreMarketFeatured');
    const listEl = $('#exploreMarketList');
    const countEl = $('#exploreMarketCount');
    if (!data || !featuredEl || !listEl) return;

    const query = (state.explore.marketQuery || '').trim().toUpperCase();
    const spot = data.spotlight || {};
    const orderedSpot = [spot.BTC, spot.ETH, spot.SOL, spot.TON].filter(Boolean);
    featuredEl.classList.toggle('hidden', Boolean(query));
    featuredEl.innerHTML = orderedSpot.map((c, idx) => {
      const pct = Number(c.change_percent || 0);
      const wide = idx === 0 || idx === 3;
      return `
        <button type="button" class="explore-spot-card ${wide ? 'is-wide' : ''}" data-action="explore-open-coin" data-symbol="${esc(c.symbol)}">
          <div class="explore-spot-top">
            <div class="explore-spot-name"><strong>${esc(c.symbol)} / USD</strong><small>${esc(c.name)}</small></div>
            <span class="chart-delta-pill ${pct >= 0 ? 'up' : 'down'}">${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%</span>
          </div>
          <div class="explore-spot-price">${esc(formatUsdPrice(c.price))}</div>
          ${renderSparklineSvg(c.sparkline, pct >= 0)}
        </button>`;
    }).join('');

    const filtered = (data.coins || []).filter(c => {
      if (!query) return true;
      return String(c.symbol || '').toUpperCase().includes(query) || String(c.name || '').toUpperCase().includes(query);
    });
    if (countEl) countEl.textContent = `${filtered.length} USD pairs`;
    listEl.innerHTML = filtered.length ? filtered.map(c => {
      const pct = Number(c.change_percent || 0);
      return `
        <button type="button" class="explore-coin-row" data-action="explore-open-coin" data-symbol="${esc(c.symbol)}">
          <span class="explore-coin-left">
            <span class="explore-coin-badge">${esc(String(c.symbol || '?').slice(0, 4))}</span>
            <span><strong>${esc(c.symbol)} / USD</strong><small>24h Vol $${Number(c.volume_usd || 0).toLocaleString('en-US', {maximumFractionDigits: 0})}</small></span>
          </span>
          <span class="explore-coin-right">
            <strong>${esc(formatUsdPrice(c.price))}</strong>
            <span class="chart-delta-pill ${pct >= 0 ? 'up' : 'down'}">${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%</span>
          </span>
        </button>`;
    }).join('') : `<div class="empty-state"><p>${esc(t('noResults'))}</p></div>`;
  }

  async function loadExploreMarketOverview() {
    if ($('#exploreMarketList')) $('#exploreMarketList').innerHTML = `<div class="loading-line">${esc(t('loading'))}</div>`;
    try {
      const data = await api('/api/explore/market/overview');
      state.explore.marketData = data;
      renderExploreMarketCoins();
      const spotRows = Object.values(data?.spotlight || {});
      const sample = spotRows.length ? spotRows : (data?.coins || []).slice(0, 8);
      if (sample.length) {
        const avg = sample.reduce((a, c) => a + Number(c.change_percent || 0), 0) / sample.length;
        state.explore.engine?.setMarketSentiment?.(avg);
        const mover = sample.find((c) => Math.abs(Number(c.change_percent || 0)) >= 4);
        if (mover) state.explore.engine?.triggerWhalePulse?.(Number(mover.change_percent || 0) >= 0);
      }
    } catch (e) {
      if ($('#exploreMarketList')) $('#exploreMarketList').innerHTML = `<div class="empty-state"><p>${esc(e.message)}</p></div>`;
    }
  }

  async function openExploreCoinDetail(symbol, range = '1h') {
    const sym = String(symbol || 'BTC').toUpperCase();
    state.explore.coinSymbol = sym;
    state.explore.coinRange = range;
    setExploreSubView('coin');
    $$('#coinDetailRanges button').forEach(b => b.classList.toggle('active', b.dataset.range === range));
    if ($('#coinDetailTitle')) $('#coinDetailTitle').textContent = `${sym} / USD`;
    try {
      const data = await api(`/api/explore/market/klines?symbol=${encodeURIComponent(sym)}&interval=${encodeURIComponent(range)}`);
      state.explore.coinData = data;
      const pct = Number(data.change_percent || 0);
      if ($('#coinDetailPrice')) $('#coinDetailPrice').textContent = formatUsdPrice(data.current_price);
      if ($('#coinDetailMeta')) $('#coinDetailMeta').textContent = `High ${formatUsdPrice(data.high)} · Low ${formatUsdPrice(data.low)}`;
      if ($('#coinDetailChange')) {
        $('#coinDetailChange').className = `chart-delta-pill ${pct >= 0 ? 'up' : 'down'}`;
        $('#coinDetailChange').textContent = `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`;
      }
      mountExchangeChart('coin', 'coinKlineChartCanvas', 'coinDetailInspect', data.points || [], {
        accent: pct >= 0 ? '#64e3b5' : '#ff7e92',
        secondary: '#4fe3e8',
        resetZoom: true,
      });
      state.explore.engine?.setCandlestickData?.(data.points || []);
    } catch (e) { toast(e.message, 'error'); }
  }

  async function saveNovaPriceSettings() {
    const minVal = Number($('#novaPriceMinUsd')?.value);
    const maxVal = Number($('#novaPriceMaxUsd')?.value);
    if (!Number.isFinite(minVal) || minVal < 0.0001 || minVal > 1000000) throw new Error('Minimum USD price must be between 0.0001 and 1,000,000');
    if (!Number.isFinite(maxVal) || maxVal < minVal || maxVal > 1000000) throw new Error('Maximum USD price cannot be lower than minimum USD price');
    await saveSettings({
      nova_price_min_usd: Number(minVal.toFixed(4)),
      nova_price_max_usd: Number(maxVal.toFixed(4)),
    });
  }

  /* ── Delegated Event Listeners ──────────────────────────────────────── */
  document.addEventListener('click', async (event) => {
    const ownerSummary = event.target.closest('.owner-section > summary');
    if (ownerSummary) { event.preventDefault(); openOwnerSection(ownerSummary.parentElement); return; }
    const btn = event.target.closest('[data-action],[data-page],[data-board]');
    if (!btn) return;
    try {
      if (btn.dataset.page) { showPage(btn.dataset.page); return; }
      if (btn.dataset.board) { loadLeaderboard(btn.dataset.board); return; }
      const action = btn.dataset.action;

      if (action === 'home') showPage('home');
      else if (action === 'select-palette') { setPalette(btn.dataset.palette, true); closeModal(); }
      else if (action === 'back') navigateBack();
      else if (action === 'close-modal') closeModal();
      else if (action === 'modal-backdrop' && event.target === btn) closeModal();
      else if (action === 'showcase-prev') stepShowcase(-1);
      else if (action === 'showcase-next') stepShowcase(1);
      else if (action === 'showcase-dot') { state.showcase.index = Number(btn.dataset.index || 0); renderShowcaseCard(); }
      else if (action === 'inspect-showcase') await inspectShowcaseCard(btn.dataset.id);
      else if (action === 'toggle-wallet-address') { state.walletAddressRevealed = !state.walletAddressRevealed; renderWalletAddress(); }
      else if (action === 'open-transfer') openTransferModal();
      else if (action === 'copy-address') { await navigator.clipboard.writeText(state.wallet.wallet_address); toast(t('copied')); }
      else if (action === 'transaction-detail') {
        const rows = JSON.parse($('#transactionList').dataset.rows || '[]');
        const row = rows[Number(btn.dataset.tx)];
        if (row) openTransactionDetails(row);
      }
      else if (action === 'open-market-rarity-picker') openPickerModal({title: t('rarity'), options: rarityPickerOptions(state.marketplaceAllowedRarities), value: state.market.rarity, onSelect: (v) => { state.market.rarity = v; resetMarketplace(); }});
      else if (action === 'open-market-sort-picker') openPickerModal({title: t('playerMarket'), options: sortOptionsFor('market'), value: state.market.sort, onSelect: (v) => { state.market.sort = v; resetMarketplace(); }});
      else if (action === 'open-auction-rarity-picker') openPickerModal({title: t('rarity'), options: rarityPickerOptions(state.auctionAllowedRarities), value: state.auction.rarity, onSelect: (v) => { state.auction.rarity = v; resetAuctions(); }});
      else if (action === 'open-auction-sort-picker') openPickerModal({title: t('auctionRoom'), options: sortOptionsFor('auction'), value: state.auction.sort, onSelect: (v) => { state.auction.sort = v; resetAuctions(); }});
      else if (action === 'open-club-plan-picker') {
        const plans = state.club?.plans || [];
        openPickerModal({
          title: t('choosePlan'),
          options: plans.map(p => ({value: String(p.days), label: `${Number(p.days)} days`, sub: `${fmt(p.price)} NOVA`})),
          value: String(state.clubSelectedDays ?? ''),
          onSelect: (v) => { state.clubSelectedDays = Number(v); updateClubCost(); },
        });
      }
      else if (action === 'market-details') await openMarketDetails(btn.dataset.id);
      else if (action === 'auction-details') await openAuctionDetails(btn.dataset.id);
      else if (action === 'create-market') await openHaremPicker('market');
      else if (action === 'create-auction') await openHaremPicker('auction');
      else if (action === 'choose-harem-card') {
        const card = await api(`/api/harem?q=${btn.dataset.id}&kind=${encodeURIComponent(btn.dataset.kind)}`);
        const found = card.items.find(x => x.character_id === Number(btn.dataset.id));
        if (found) openListForm(found, btn.dataset.kind);
      }
      else if (action === 'my-market') await openMyListings('market');
      else if (action === 'my-auctions') await openMyListings('auction');
      else if (action === 'cancel-owned') cancelOwned(btn.dataset.kind, btn.dataset.id);
      else if (action === 'claim-daily') await claimDaily();
      else if (action === 'redeem-airdrop') await redeemAirdrop();
      else if (action === 'open-updates-channel') openUpdatesChannel();
      else if (action === 'cleanup') await cleanup();
      else if (action === 'save-showcase-settings') {
        const val = $('#homeShowcaseRarity').value;
        await saveSettings({home_showcase_rarity_id: val ? Number(val) : null}, loadShowcase);
      }
      else if (action === 'save-transfer-settings') await saveSettings({transfer_fee_percent: Number($('#transferFee').value), transfer_fee_cap: $('#transferCap').value, min_transfer: $('#transferMin').value});
      else if (action === 'save-market-settings') await saveSettings({marketplace_fee_percent: Number($('#marketFee').value), marketplace_fee_cap: $('#marketCap').value, marketplace_allowed_rarities: selectedRarities('marketplaceRarityAllow')});
      else if (action === 'save-daily-settings') await saveSettings({daily_claims: Number($('#dailyClaims').value), daily_reward_min: $('#dailyMin').value, daily_reward_max: $('#dailyMax').value});
      else if (action === 'add-auction-range') { const steps = readAuctionBidSteps(); if (steps.length >= 12) throw new Error('A maximum of 12 bid ranges is allowed'); const last = steps[steps.length - 1]; steps.push({min: last?.max ?? 0, max: null, step: last?.step ?? 1}); renderAuctionBidSteps(steps); }
      else if (action === 'remove-auction-range') { const steps = readAuctionBidSteps(); if (steps.length <= 1) throw new Error('At least one bid range must remain'); steps.splice(Number(btn.dataset.index), 1); renderAuctionBidSteps(steps); }
      else if (action === 'save-auction-settings') await saveSettings({auction_fee_percent: Number($('#auctionFee').value), auction_fee_cap: $('#auctionCap').value, auction_extension_minutes: Number($('#auctionExtension').value), auction_bid_steps: readAuctionBidSteps(), auction_allowed_rarities: selectedRarities('auctionRarityAllow')});
      else if (action === 'add-lootbox-preset') {
        syncLootboxBuilderFromDom();
        const presetKey = LOOTBOX_PRESETS[btn.dataset.preset] ? btn.dataset.preset : 'custom';
        const cfg = LOOTBOX_PRESETS[presetKey];
        const suffix = String(Date.now()).slice(-4);
        state.lootboxBoxes.push({
          id: `${presetKey}-${suffix}`,
          name: cfg.name,
          price: cfg.price,
          enabled: false,
          theme_color: cfg.theme_color,
          preset: presetKey,
          prizes: [{name: 'NOVA Reward', chance: 100, rewards: [{type: 'nova', amount: '25.00'}]}],
        });
        renderLootboxBuilder(state.lootboxBoxes);
      }
      else if (action === 'import-legacy-lootbox') {
        syncLootboxBuilderFromDom();
        state.lootboxBoxes.push({
          id: 'classic',
          name: 'Classic LootBox',
          price: String(state.settings?.lootbox_price || '50.00'),
          enabled: Boolean(state.settings?.lootbox_enabled),
          theme_color: '#8c52ff',
          preset: 'epic',
          prizes: JSON.parse(JSON.stringify(state.settings?.lootbox_prizes || [])),
        });
        renderLootboxBuilder(state.lootboxBoxes);
      }
      else if (action === 'lb-remove-box') { syncLootboxBuilderFromDom(); state.lootboxBoxes.splice(Number(btn.dataset.box), 1); renderLootboxBuilder(state.lootboxBoxes); }
      else if (action === 'lb-add-prize') { syncLootboxBuilderFromDom(); state.lootboxBoxes[Number(btn.dataset.box)]?.prizes.push({name: 'New prize', chance: 10, rewards: [{type: 'nova', amount: '10.00'}]}); renderLootboxBuilder(state.lootboxBoxes); }
      else if (action === 'lb-remove-prize') { syncLootboxBuilderFromDom(); state.lootboxBoxes[Number(btn.dataset.box)]?.prizes.splice(Number(btn.dataset.prize), 1); renderLootboxBuilder(state.lootboxBoxes); }
      else if (action === 'lb-add-reward') { syncLootboxBuilderFromDom(); state.lootboxBoxes[Number(btn.dataset.box)]?.prizes[Number(btn.dataset.prize)]?.rewards.push({type: 'nova', amount: '10.00'}); renderLootboxBuilder(state.lootboxBoxes); }
      else if (action === 'lb-remove-reward') {
        syncLootboxBuilderFromDom();
        const prizeRewards = state.lootboxBoxes[Number(btn.dataset.box)]?.prizes[Number(btn.dataset.prize)]?.rewards;
        if (!prizeRewards || prizeRewards.length <= 1) throw new Error('Each prize must contain at least 1 reward item');
        prizeRewards.splice(Number(btn.dataset.reward), 1);
        renderLootboxBuilder(state.lootboxBoxes);
      }
      else if (action === 'save-lootboxes-catalogue') await saveLootboxesCatalogue();
      else if (action === 'grant-free-lootbox') await grantFreeLootbox();
      else if (action === 'save-club-settings') await saveNovaClubSettings();
      else if (action === 'grant-club-membership') await grantNovaClub();
      else if (action === 'add-club-plan') { const plans = readClubPlans(); if (plans.length >= 12) throw new Error('A maximum of 12 subscription plans is allowed'); plans.push({days: 30, price: '3000.00'}); renderClubPlans(plans); }
      else if (action === 'remove-club-plan') { const plans = readClubPlans(); if (plans.length <= 1) throw new Error('At least one subscription plan must remain'); plans.splice(Number(btn.dataset.index), 1); renderClubPlans(plans); }
      else if (action === 'lookup-owner-user') await lookupOwnerUser();
      else if (action === 'adjust-owner-user-balance') confirmOwnerUserBalanceAdjust();
      else if (action === 'add-slot-range') {
        const ranges = readSlotScoreRanges();
        if (ranges.length >= 64) throw new Error('A maximum of 64 score bands is allowed');
        let splitIndex = -1, span = 1;
        ranges.forEach((item, index) => {
          if (item.min_score === 64 && item.max_score === 64) return;
          const current = item.max_score - item.min_score + 1;
          if (current > span) { span = current; splitIndex = index; }
        });
        if (splitIndex < 0) throw new Error('Every score from 1 to 63 already has its own payout band');
        const range = ranges[splitIndex], mid = Math.floor((range.min_score + range.max_score) / 2);
        const next = {min_score: mid + 1, max_score: range.max_score, multiplier: range.multiplier};
        range.max_score = mid;
        ranges.splice(splitIndex + 1, 0, next);
        renderSlotScoreRanges(ranges);
      }
      else if (action === 'remove-slot-range') {
        const ranges = readSlotScoreRanges();
        const index = Number(btn.dataset.index);
        if (ranges.length <= 2) throw new Error('At least one score band (1–63) and the 777 jackpot band (64) must remain');
        if (ranges[index]?.min_score === 64 && ranges[index]?.max_score === 64) throw new Error('Score 64 is the dedicated 777 jackpot band and cannot be deleted');
        if (index > 0 && !(ranges[index - 1].min_score === 64 && ranges[index - 1].max_score === 64)) {
          ranges[index - 1].max_score = ranges[index].max_score;
        } else if (ranges[index + 1] && !(ranges[index + 1].min_score === 64 && ranges[index + 1].max_score === 64)) {
          ranges[index + 1].min_score = ranges[index].min_score;
        } else {
          throw new Error('At least one band covering 1–63 must remain');
        }
        ranges.splice(index, 1);
        renderSlotScoreRanges(ranges);
      }
      else if (action === 'save-slot-settings') await saveSlotSettings();
      else if (action === 'save-mines-settings') await saveSettings({
        mines_min_bet: $('#minesMinBet').value,
        mines_max_bet: $('#minesMaxBet').value,
        mines_house_edge_percent: Number($('#minesHouseEdge').value),
        mines_dynamic_edge_max_percent: Number($('#minesDynamicMaxEdge')?.value ?? $('#minesHouseEdge').value),
        mines_custom_min_bombs: Number($('#minesCustomMin').value),
        mines_custom_max_bombs: Number($('#minesCustomMax').value),
      });
      else if (action === 'save-plinko-settings') await savePlinkoSettings();
      else if (action === 'toggle-lootbox-prizes') {
        state.lootboxExpanded = !state.lootboxExpanded;
        const selected = (state.lootboxInfo?.boxes || []).find(b => b.id === state.lootboxBoxId) || null;
        renderLootboxPrizes(selected?.prizes || state.lootboxInfo?.prizes || []);
      }
      else if (action === 'select-plinko-risk') selectPlinkoRisk(btn.dataset.risk);
      else if (action === 'drop-plinko') await dropPlinko();
      else if (action === 'open-lootbox') await openLootbox();
      else if (action === 'select-lootbox') { state.lootboxBoxId = btn.dataset.boxId; state.lootboxKey = null; await loadLootbox(); }
      else if (action === 'club-purchase') await purchaseClub();
      else if (action === 'club-claim') await claimClubReward();
      else if (action === 'club-cashback-withdraw') await withdrawClubCashback();
      else if (action === 'slot-play') await playSlot();
      else if (action === 'select-mines-mode') selectMinesMode(btn.dataset.mode);
      else if (action === 'start-mines') await startMines();
      else if (action === 'reveal-mines') await revealMines(btn.dataset.cell);
      else if (action === 'cashout-mines') await cashoutMines();
      else if (action === 'cancel-mines') cancelMines();
      else if (action === 'new-mines') {
        state.mines.game = null;
        $('#minesBoard').dataset.renderedGameId = '';
        $('#minesSetupPanel').classList.remove('hidden');
        $('#minesGamePanel').classList.add('hidden');
      }
      else if (action === 'create-airdrop') await createOwnerAirdrop();
      else if (action === 'treasury-transfer') await treasuryAction('transfer');
      else if (action === 'treasury-burn') await treasuryAction('burn');
      else if (action === 'save-nova-price-settings') await saveNovaPriceSettings();
      else if (action === 'explore-focus') triggerExploreFlyIn(btn.dataset.target);
      else if (action === 'explore-open-target') triggerExploreFlyIn(btn.dataset.target);
      else if (action === 'explore-back-top') {
        if (state.explore.view !== 'space') setExploreSubView('space');
        else showPage('home');
      }
      else if (action === 'explore-exit-home') showPage('home');
      else if (action === 'explore-try-rotate') await enterLandscapeLock({userGesture: true});
      else if (action === 'explore-toggle-360') {
        state.explore.engine?.toggleWideMode?.();
        $('#exploreSwipeHint')?.classList.add('is-hidden');
      }
      else if (action === 'explore-nudge') {
        const dx = Number(btn.dataset.dx || 0);
        const dy = Number(btn.dataset.dy || 0);
        state.explore.engine?.nudgeView?.(dx, dy);
        $('#exploreSwipeHint')?.classList.add('is-hidden');
      }
      else if (action === 'explore-back-space') setExploreSubView('space');
      else if (action === 'explore-reset-cam') state.explore.engine?.resetDestinationCamera?.();
      else if (action === 'explore-reset-layout') resetSpatialLayout();
      else if (action === 'explore-toggle-hud') setExploreHudHidden(!state.explore.hudHidden);
      else if (action === 'explore-cycle-quality') {
        const idx = EXPLORE_QUALITY_ORDER.indexOf(state.explore.quality || 'ultra');
        const next = EXPLORE_QUALITY_ORDER[(idx + 1) % EXPLORE_QUALITY_ORDER.length];
        syncExploreQualityUi(next);
        state.explore.engine?.setQuality?.(next);
        state.explore.engine?.playUiTone?.('tap');
      }
      else if (action === 'explore-toggle-tour') {
        const nextMode = state.explore.cameraMode === 'tour' ? 'orbit' : 'tour';
        state.explore.engine?.setCameraMode?.(nextMode);
        syncExploreCameraModeUi(nextMode);
        state.explore.engine?.playUiTone?.('tap');
        $('#exploreSwipeHint')?.classList.add('is-hidden');
      }
      else if (action === 'explore-toggle-pilot') {
        const nextMode = state.explore.cameraMode === 'pilot' ? 'orbit' : 'pilot';
        state.explore.engine?.setCameraMode?.(nextMode);
        syncExploreCameraModeUi(nextMode);
        state.explore.engine?.playUiTone?.('tap');
        $('#exploreSwipeHint')?.classList.add('is-hidden');
        if (nextMode === 'pilot') toast('Pilot mode active · WASD / Arrows or D-pad');
      }
      else if (action === 'explore-photo-mode') {
        setExplorePhotoMode(!state.explore.photoMode);
        state.explore.engine?.playUiTone?.('tap');
      }
      else if (action === 'explore-save-photo') saveExploreSnapshot();
      else if (action === 'explore-toggle-audio') {
        const willOpen = !state.explore.musicDrawerOpen;
        if (willOpen && !state.explore.audioEnabled) {
          syncExploreAudioUi(true);
          state.explore.engine?.setAudioEnabled?.(true);
          state.explore.engine?.playUiTone?.('enter');
        }
        setExploreMusicDrawerOpen(willOpen);
      }
      else if (action === 'explore-close-music') setExploreMusicDrawerOpen(false);
      else if (action === 'explore-music-power') {
        const nextOn = !state.explore.audioEnabled;
        syncExploreAudioUi(nextOn);
        state.explore.engine?.setAudioEnabled?.(nextOn);
        if (nextOn) state.explore.engine?.playUiTone?.('enter');
      }
      else if (action === 'explore-select-track') {
        const idx = Number(btn.dataset.track || 0);
        state.explore.trackIndex = idx;
        try { localStorage.setItem('nova-explore-track', String(idx)); } catch {}
        if (!state.explore.audioEnabled) {
          syncExploreAudioUi(true);
          state.explore.engine?.setAudioEnabled?.(true);
        }
        state.explore.engine?.selectTrack?.(idx);
        syncExploreMusicDrawerUi();
      }
      else if (action === 'explore-toggle-reactive') {
        state.explore.musicReactive = !state.explore.musicReactive;
        try { localStorage.setItem('nova-explore-reactive', state.explore.musicReactive ? '1' : '0'); } catch {}
        state.explore.engine?.setMusicReactive?.(state.explore.musicReactive);
        syncExploreMusicDrawerUi();
      }
      else if (action === 'explore-close-cointip') hideExploreCoinTooltip();
      else if (action === 'explore-close-infotip') hideExploreInfoTooltip();
      else if (action === 'explore-cointip-open') {
        const sym = state.explore.coinTipSymbol;
        hideExploreCoinTooltip();
        if (sym === 'NOVA') await openExploreTarget('universe');
        else if (sym) await openExploreCoinDetail(sym, '1h');
      }
      else if (action === 'spatial-collapse') {
        const card = btn.closest('.spatial-card');
        if (card) {
          const collapsed = card.classList.toggle('is-collapsed');
          btn.textContent = collapsed ? '+' : '–';
        }
      }
      else if (action === 'spatial-minimize') minimizeSpatialCard(btn.closest('.spatial-card'));
      else if (action === 'spatial-restore') restoreSpatialCard(btn.dataset.cardId);
      else if (action === 'explore-refresh-planet') await loadExplorePlanetStats();
      else if (action === 'explore-planet-tab') renderExplorePlanetLeaders(btn.dataset.kind);
      else if (action === 'nova-usd-range') await loadNovaUsdSeries(btn.dataset.range);
      else if (action === 'chart-zoom') zoomExploreChart(btn.dataset.chart, btn.dataset.dir);
      else if (action === 'explore-refresh-market') await loadExploreMarketOverview();
      else if (action === 'explore-open-coin') await openExploreCoinDetail(btn.dataset.symbol, '1h');
      else if (action === 'explore-back-market') setExploreSubView('market');
      else if (action === 'coin-kline-range') await openExploreCoinDetail(state.explore.coinSymbol || 'BTC', btn.dataset.range);
    } catch (e) { toast(e.message || 'Something went wrong', 'error'); }
  });

  document.addEventListener('input', event => {
    if (event.target.matches('[data-prize-chance]')) refreshLootboxChanceBars();
    if (event.target.matches('[data-box-color-input]')) {
      const card = event.target.closest('.lootbox-builder-card');
      card?.style.setProperty('--box-accent', event.target.value);
    }
    if (event.target.matches('[data-box-name-input], [data-box-id-input], [data-box-enabled-input]')) {
      const boxes = syncLootboxBuilderFromDom();
      updateLootboxGrantChoices(boxes);
    }
  });

  document.addEventListener('change', event => {
    if (event.target.matches('[data-club-reward-type]')) {
      const row = event.target.closest('.club-reward-row');
      row.querySelectorAll('[data-club-reward-field]').forEach(field => field.classList.toggle('hidden', field.dataset.clubRewardField !== event.target.value));
    }
    if (event.target.matches('[data-reward-type]')) {
      const item = event.target.closest('.lootbox-reward-item');
      const cards = event.target.value === 'cards';
      item.querySelector('.reward-nova-field').classList.toggle('hidden', cards);
      item.querySelector('.reward-cards-fields').classList.toggle('hidden', !cards);
      if (cards) {
        const raritySelect = item.querySelector('[data-reward-rarity]');
        if (raritySelect && !raritySelect.value && state.rarities.length) {
          raritySelect.value = String(state.rarities[0].rarity_id);
        }
      }
    }
    if (event.target.matches('[data-box-preset-input]')) {
      const card = event.target.closest('.lootbox-builder-card');
      const preset = LOOTBOX_PRESETS[event.target.value] || LOOTBOX_PRESETS.custom;
      const colorInput = card?.querySelector('[data-box-color-input]');
      const badge = card?.querySelector('.lootbox-preset-badge');
      if (colorInput && event.target.value !== 'custom') {
        colorInput.value = preset.theme_color;
        card.style.setProperty('--box-accent', preset.theme_color);
      }
      if (badge) badge.textContent = event.target.value;
    }
  });

  document.addEventListener('click', event => {
    const target = event.target.closest('#themeButton, #languageButton, #paletteButton');
    if (!target) return;
    if (target.id === 'themeButton') { setTheme(document.body.dataset.theme === 'dark' ? 'light' : 'dark'); }
    if (target.id === 'languageButton') { const next = state.lang === 'en' ? 'fa' : 'en'; setLanguage(next); }
    if (target.id === 'paletteButton') { openPaletteModal(); }
  });

  $('#exploreMarketSearch')?.addEventListener('input', (e) => {
    state.explore.marketQuery = e.target.value || '';
    renderExploreMarketCoins();
  });

  $('#exploreVolumeSlider')?.addEventListener('input', (e) => {
    const pct = Math.max(0, Math.min(100, Number(e.target.value) || 0));
    state.explore.volume = pct / 100;
    try { localStorage.setItem('nova-explore-volume', String(state.explore.volume)); } catch {}
    if ($('#exploreVolumeValue')) $('#exploreVolumeValue').textContent = `${Math.round(pct)}%`;
    state.explore.engine?.setVolume?.(state.explore.volume);
  });

  $('#exploreDpad')?.addEventListener('pointerdown', (e) => {
    const btn = e.target.closest('.dpad-btn');
    if (!btn) return;
    stopDpadHold();
    const dx = Number(btn.dataset.dx || 0);
    const dy = Number(btn.dataset.dy || 0);
    state.explore.engine?.nudgeView?.(dx, dy);
    $('#exploreSwipeHint')?.classList.add('is-hidden');
    exploreDpadTimer = setInterval(() => {
      state.explore.engine?.nudgeView?.(dx * 0.65, dy * 0.65);
    }, 95);
  });
  window.addEventListener('pointerup', stopDpadHold, {passive: true});
  window.addEventListener('pointercancel', stopDpadHold, {passive: true});

  bindMarketFilters();
  init();
})();
