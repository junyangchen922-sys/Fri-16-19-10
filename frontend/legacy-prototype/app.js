const products = [
  {
    id: "p1", title: "Sony WH-1000XM5 noise-cancelling headphones", price: 899, oldPrice: 2499, seller: "Mina's Finds", location: "Hangzhou", condition: "Lightly used", category: "Tech", tag: "Trending",
    image: "https://images.unsplash.com/photo-1618366712010-f4ae9c647dcb?auto=format&fit=crop&w=900&q=85", keywords: ["headphones", "laptops"], wanted: 26,
    description: "Owned for less than a year and kept in great shape. Everything works perfectly. Includes the case and original cable; Hangzhou metro meet-up is welcome.",
    avatar: "https://i.pravatar.cc/120?img=32", rating: "Excellent", response: "Replies in about 8 min",
    gallery: ["https://images.unsplash.com/photo-1618366712010-f4ae9c647dcb?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1546435770-a3e426bf472b?auto=format&fit=crop&w=500&q=80", "https://images.unsplash.com/photo-1484704849700-f032a568e944?auto=format&fit=crop&w=500&q=80", "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=500&q=80"]
  },
  {
    id: "p2", title: "Vintage cream mini bag, easy daily carry", price: 128, oldPrice: 399, seller: "Orange Soda", location: "Shanghai", condition: "Like new", category: "Style", tag: "Today's pick",
    image: "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=900&q=85", keywords: ["bag", "bags", "daily bags"], wanted: 18,
    description: "Carried twice. It fits a phone, card holder and lipstick, with soft leather and spotless hardware.",
    avatar: "https://i.pravatar.cc/120?img=47", rating: "Great", response: "Replies in about 25 min",
    gallery: ["https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1566150905458-1bf1fc113f0d?auto=format&fit=crop&w=500&q=80", "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=500&q=80"]
  },
  {
    id: "p3", title: "Marshall Emberton II speaker, black & brass", price: 760, oldPrice: 1499, seller: "Still & Moving", location: "Guangzhou", condition: "Lightly used", category: "Tech", tag: "Under half price",
    image: "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=900&q=85", keywords: ["speaker", "laptops"], wanted: 42,
    description: "The black and brass finish is timeless, with strong battery life and clear sound. Selling because I upgraded; local listening is welcome.",
    avatar: "https://i.pravatar.cc/120?img=12", rating: "Excellent", response: "Replies in about 12 min",
    gallery: ["https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1545454675-3531b543be5d?auto=format&fit=crop&w=500&q=80", "https://images.unsplash.com/photo-1589003077984-894e133dabab?auto=format&fit=crop&w=500&q=80"]
  },
  {
    id: "p4", title: "Fujifilm Instax mini 11 camera", price: 399, oldPrice: 699, seller: "Southbound", location: "Nanjing", condition: "Like new", category: "Hobbies", tag: "Film included",
    image: "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=900&q=85", keywords: ["camera", "cameras"], wanted: 15,
    description: "White mini 11 with one sealed film pack and the original strap. Works perfectly for gifts or travel memories.",
    avatar: "https://i.pravatar.cc/120?img=5", rating: "Great", response: "Replies in about 40 min",
    gallery: ["https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1526170375885-4d8ecf77b99f?auto=format&fit=crop&w=500&q=80", "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=500&q=80"]
  },
  {
    id: "p5", title: "MUJI solid wood folding table for small spaces", price: 168, oldPrice: 399, seller: "Evening Letters", location: "Suzhou", condition: "Good used", category: "Home", tag: "Pickup preferred",
    image: "https://images.unsplash.com/photo-1533090481720-856c6e3c1fdc?auto=format&fit=crop&w=900&q=85", keywords: ["camp gear", "home"], wanted: 9,
    description: "A compact MUJI-style desk that folds flat for easy storage. One light mark on the surface, otherwise in good shape.",
    avatar: "https://i.pravatar.cc/120?img=16", rating: "Great", response: "Replies in about 1 hour",
    gallery: ["https://images.unsplash.com/photo-1533090481720-856c6e3c1fdc?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1493663284031-b7e3aefcae8e?auto=format&fit=crop&w=500&q=80"]
  },
  {
    id: "p6", title: "On Cloud 5 running shoes, women's US 6.5", price: 299, oldPrice: 899, seller: "July Sea", location: "Beijing", condition: "Lightly used", category: "Sports", tag: "Easy fit",
    image: "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=85", keywords: ["sports", "running"], wanted: 33,
    description: "A versatile white pair with minimal outsole wear. Great for daily commutes and light workouts; original box included.",
    avatar: "https://i.pravatar.cc/120?img=25", rating: "Excellent", response: "Replies in about 15 min",
    gallery: ["https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1552346154-21d32810aba3?auto=format&fit=crop&w=500&q=80", "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?auto=format&fit=crop&w=500&q=80"]
  },
  {
    id: "p7", title: "Nintendo Switch Lite, coral", price: 920, oldPrice: 1399, seller: "Sweet Tooth", location: "Chengdu", condition: "Like new", category: "Gaming", tag: "Case included",
    image: "https://images.unsplash.com/photo-1578303512597-81e6cc155b3e?auto=format&fit=crop&w=900&q=85", keywords: ["gaming", "console"], wanted: 51,
    description: "Used lightly for Animal Crossing. Buttons, sticks and screen are all in excellent shape. Includes a clear protective case.",
    avatar: "https://i.pravatar.cc/120?img=44", rating: "Excellent", response: "Replies in about 10 min",
    gallery: ["https://images.unsplash.com/photo-1578303512597-81e6cc155b3e?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1592840062661-64ee273a4e76?auto=format&fit=crop&w=500&q=80"]
  },
  {
    id: "p8", title: "Handmade ceramic coffee cups, pair of two", price: 68, oldPrice: 129, seller: "The Studio", location: "Jingdezhen", condition: "New", category: "Home", tag: "Handmade",
    image: "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?auto=format&fit=crop&w=900&q=85", keywords: ["candles", "home"], wanted: 12,
    description: "Studio-made in two complementary colors. Smooth rims for pour-over or lattes, packed carefully for shipping.",
    avatar: "https://i.pravatar.cc/120?img=53", rating: "Great", response: "Replies in about 2 hours",
    gallery: ["https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?auto=format&fit=crop&w=900&q=85", "https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=500&q=80"]
  }
];

const categories = [
  ["sparkles", "Discover"], ["smartphone", "Tech"], ["shirt", "Style"], ["home", "Home"], ["gamepad-2", "Gaming"], ["camera", "Hobbies"], ["dumbbell", "Sports"], ["book-open", "Books"]
];
const profileListings = products.slice(0, 6);
const state = {
  activeCategory: "Discover",
  activeTab: "All",
  searchQuery: "",
  activeChat: "u1",
  selectedProduct: "p1",
  galleryIndex: 0,
  favorite: false,
  accountView: "purchased",
  orderTab: "All",
  comments: [
    { name: "Abby", avatar: "https://i.pravatar.cc/80?img=15", time: "Today 10:24", text: "Is the headset still available? Can I use platform inspection?", reply: "Yes, it is. Platform inspection is supported." },
    { name: "Momo", avatar: "https://i.pravatar.cc/80?img=28", time: "Yesterday 18:05", text: "How long does the battery last in real use?" }
  ],
  chats: {
    u1: { name: "Mina's Finds", avatar: "https://i.pravatar.cc/120?img=32", status: "Online", preview: "Platform inspection is supported", time: "Just now", messages: [{ text: "Hi, are you interested in the headphones?", me: false }, { text: "Yes, they look great. How is the battery life?", me: true }, { text: "Platform inspection is supported, with about 25 hours of battery.", me: false }] },
    u2: { name: "Orange Soda", avatar: "https://i.pravatar.cc/120?img=47", status: "Active 1 hour ago", preview: "I can ship it tomorrow", time: "Yesterday", messages: [{ text: "Is the bag still available?", me: true }, { text: "It is. Feel free to place an order.", me: false }, { text: "I can ship it tomorrow", me: false }] },
    u3: { name: "Still & Moving", avatar: "https://i.pravatar.cc/120?img=12", status: "Active yesterday", preview: "Local listening is welcome", time: "Monday", messages: [{ text: "Can I test the speaker in person?", me: true }, { text: "Local listening is welcome in Tianhe.", me: false }] }
  }
};

function icon(name, size = 17) { return `<i data-lucide="${name}" width="${size}" height="${size}" stroke-width="1.8"></i>`; }
function navLink(hash, label, iconName, active) { return `<button class="top-link ${active ? "active" : ""}" data-route="${hash}">${icon(iconName, 16)}<span>${label}</span></button>`; }
function escapeHtml(value) { return String(value).replace(/[&<>"']/g, character => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character])); }
function matchesSearch(product, query) {
  const normalized = query.trim().toLowerCase();
  const singular = normalized.endsWith("s") ? normalized.slice(0, -1) : "";
  const haystack = [product.title, product.category, product.location, product.seller, product.condition, product.tag, ...(product.keywords || [])].join(" ").toLowerCase();
  return haystack.includes(normalized) || (singular && haystack.includes(singular));
}
function applySearch(value) {
  state.searchQuery = value.trim();
  state.activeCategory = "Discover";
  state.activeTab = "All";
  if (location.hash !== "#home") location.hash = "#home";
  else render();
}
function header(route) {
  const active = route.split("/")[0];
  const searchPlaceholder = window.innerWidth <= 720 ? "Search" : "Search for a great find";
  return `<header class="topbar">
    <button class="brand" data-route="#home"><span class="brand-mark">${icon("repeat-2", 19)}</span><span>Second Story<small>SECONDHAND, BETTER</small></span></button>
    <div class="search-wrap">${icon("search", 17)}<input id="global-search" aria-label="Search listings" placeholder="${searchPlaceholder}" value="${escapeHtml(state.searchQuery)}" /><button class="search-btn" data-action="search">Search</button><div class="quick-links"><a href="#home" data-search="Laptops">Laptops</a><a href="#home" data-search="Camp gear">Camp gear</a><a href="#home" data-search="Cameras">Cameras</a><a href="#home" data-search="Candles">Candles</a><a href="#home" data-search="Daily bags">Daily bags</a></div></div>
    <nav class="top-actions">${navLink("#home", "Explore", "compass", active === "home" || active === "detail")}${navLink("#chat", "Messages", "message-circle", active === "chat")}<div class="profile-menu"><button class="user-menu" data-route="#profile/overview" aria-haspopup="true"><img class="avatar" src="https://i.pravatar.cc/120?img=49" alt="Profile avatar" /><span>Wind in Pines</span></button><div class="profile-popover" role="dialog" aria-label="Profile quick menu"><div class="popover-profile"><img class="popover-avatar" src="https://i.pravatar.cc/180?img=49" alt="Wind in Pines" /><div><strong>Wind in Pines</strong><p><span>5 followers</span><i></i><span>7 following</span></p></div></div><div class="popover-links"><button data-route="#profile/purchased">${icon("shopping-bag", 17)}<span>Purchased</span><b>77</b>${icon("chevron-right", 16)}</button><button data-route="#profile/sold">${icon("package-check", 17)}<span>Sold</span><b>32</b>${icon("chevron-right", 16)}</button><button data-route="#profile/saved">${icon("heart", 17)}<span>Saved</span><b>60</b>${icon("chevron-right", 16)}</button></div><div class="popover-footer"><button data-action="logout">${icon("log-out", 17)}<span>Sign out</span></button><label class="stay-signed"><span>Stay signed in</span><input type="checkbox" checked /><i aria-hidden="true"></i></label></div></div></div></nav>
  </header>`;
}
function mobileNav(route) {
  const active = route.split("/")[0];
  return `<nav class="mobile-nav"><button class="${active === "home" ? "active" : ""}" data-route="#home">${icon("home", 19)}<span>Home</span></button><button class="${active === "chat" ? "active" : ""}" data-route="#chat">${icon("message-circle", 19)}<span>Messages</span></button><button data-route="#login">${icon("plus-circle", 22)}<span>Post</span></button><button class="${active === "profile" ? "active" : ""}" data-route="#profile">${icon("user-round", 19)}<span>Profile</span></button></nav>`;
}
function shell(content, route) { return `<div class="app-shell">${header(route)}${content}${mobileNav(route)}<div class="toast" id="toast"></div></div>`; }

function homePage() {
  let visible = state.activeCategory === "Discover" ? [...products] : products.filter(p => p.category === state.activeCategory);
  if (state.searchQuery) visible = visible.filter(product => matchesSearch(product, state.searchQuery));
  if (state.activeTab === "Latest") visible = visible.reverse();
  if (state.activeTab === "Low price") visible = visible.sort((a, b) => a.price - b.price);
  const query = escapeHtml(state.searchQuery);
  const searchSummary = state.searchQuery ? `<div class="search-summary"><div><span class="card-kicker">SEARCH RESULTS</span><strong>${visible.length} result${visible.length === 1 ? "" : "s"} for “${query}”</strong></div><button class="clear-search" data-action="clear-search">${icon("x", 14)} Clear search</button></div>` : "";
  const productResults = visible.length ? visible.map(productCard).join("") : `<div class="search-empty"><span>${icon("search-x", 22)}</span><strong>No finds match “${query}”</strong><p>Try a broader keyword or browse all categories.</p><button class="btn btn-outline" data-action="clear-search">Browse all finds</button></div>`;
  return shell(`<main class="page-wrap"><section class="home-intro"><div><div class="eyebrow">TODAY'S SECONDHAND EDIT</div><h1>Give your things<br /><span style="color:var(--accent)">a second story.</span></h1><p>Good objects deserve a thoughtful next chapter.</p></div><div class="intro-note">${icon("leaf", 16)} 2,438,901 finds have found new homes</div></section><div class="home-layout"><aside class="category-rail"><p class="rail-title">BROWSE CATEGORIES</p>${categories.map(([ic, label]) => `<button class="category-item ${state.activeCategory === label ? "active" : ""}" data-category="${label}">${icon(ic, 16)}<span>${label}</span></button>`).join("")}<div class="rail-divider"></div><div class="rail-foot">${icon("shield-check", 16)}Buyer protection on every order</div></aside><section class="home-main">${searchSummary}<div class="section-toolbar"><div class="tabs"><button class="tab ${state.activeTab === "All" ? "active" : ""}" data-tab="All">All finds</button><button class="tab ${state.activeTab === "Latest" ? "active" : ""}" data-tab="Latest">Latest drops</button><button class="tab ${state.activeTab === "Low price" ? "active" : ""}" data-tab="Low price">Low price</button></div><div class="sorter">${icon("sliders-horizontal", 14)} Smart sort</div></div><div class="product-grid">${productResults}</div></section></div></main><div class="floating-tools"><button class="float-btn sell" data-route="#login" aria-label="Post an item" title="Post an item">${icon("plus", 19)}</button><button class="float-btn" data-route="#chat" aria-label="Open messages" title="Open messages">${icon("message-circle", 19)}</button></div>`, "home");
}
function productCard(p) { return `<article class="product-card" data-route="#detail/${p.id}"><div class="product-image-wrap"><img src="${p.image}" alt="${p.title}" loading="lazy" /><span class="image-tag">${p.tag}</span><button class="heart-btn" data-action="card-favorite" aria-label="Save item">${icon("heart", 15)}</button></div><div class="product-body"><h3 class="product-title">${p.title}</h3><div class="product-meta"><span>${p.condition}</span><span>${p.location}</span></div><div class="product-foot"><div><span class="price">${p.price}</span>${p.oldPrice ? `<span class="old-price">¥${p.oldPrice}</span>` : ""}</div><div class="seller-line"><img src="${p.avatar}" alt="${p.seller}" /><span>${p.seller}</span><span class="want-count">${p.wanted} interested</span></div></div></div></article>`; }

function detailPage(id) {
  const p = products.find(item => item.id === id) || products[0]; state.selectedProduct = p.id;
  return shell(`<main class="page-wrap detail-page"><button class="back-link" data-route="#home">${icon("arrow-left", 14)} Back to explore</button><div class="detail-grid"><section><div class="gallery-card"><div class="gallery-main"><img src="${p.gallery[state.galleryIndex] || p.image}" alt="${p.title}" /></div><div class="gallery-thumbs">${p.gallery.map((img, i) => `<button class="thumb ${i === state.galleryIndex ? "active" : ""}" data-gallery="${i}"><img src="${img}" alt="Product image ${i+1}" /></button>`).join("")}</div></div><div class="seller-card"><img class="avatar" src="${p.avatar}" alt="${p.seller}" /><div class="seller-main"><div class="seller-name">${p.seller}</div><div class="seller-info">${p.location} · ${p.response}</div></div><div class="seller-score"><strong>${icon("badge-check", 12)} ${p.rating}</strong><span>Seller rating</span></div><button class="icon-btn" data-route="#profile" title="View seller profile">${icon("chevron-right", 17)}</button></div></section><section><div class="detail-info"><div class="tag-row"><span class="pill hot">${p.tag}</span><span class="pill">${p.category}</span><span class="pill">${p.condition}</span></div><h1 class="detail-title">${p.title}</h1><p class="detail-desc">${p.description}</p><div class="detail-price"><strong>${p.price}</strong><del>¥${p.oldPrice}</del></div><div class="detail-facts"><div class="fact"><b>Shipping</b><span>Free</span></div><div class="fact"><b>Posted</b><span>2 days ago</span></div><div class="fact"><b>Interested</b><span>${p.wanted} people</span></div></div><div class="detail-actions"><button class="btn btn-outline" data-action="favorite">${icon(state.favorite ? "heart-off" : "heart", 16)} ${state.favorite ? "Saved" : "Save"}</button><button class="btn btn-primary" data-action="message">${icon("message-circle", 16)} I'm interested</button></div></div></section></div><section class="comments-card" id="comments"><div class="comments-head"><h2>Questions · ${state.comments.length}</h2><span>Keep it friendly and useful</span></div><div class="comment-form"><textarea id="comment-input" placeholder="Ask the seller a question..."></textarea><button class="btn btn-primary" data-action="comment">Post question</button></div>${state.comments.map(comment => `<div class="comment"><img src="${comment.avatar}" alt="${comment.name}" /><div class="comment-content"><div class="comment-top"><strong>${comment.name}</strong><span>${comment.time}</span></div><p>${comment.text}</p>${comment.reply ? `<div class="sub-comment">Seller reply: ${comment.reply}</div>` : ""}</div></div>`).join("")}</section></main>`, "detail");
}

const orders = [
  { id: "o1", seller: "Mina's Finds", avatar: "https://i.pravatar.cc/120?img=32", status: "To receive", item: "Sony WH-1000XM5 noise-cancelling headphones", image: products[0].image, price: 899, detail: "Platform inspection passed · Free shipping", actions: ["Contact seller", "Confirm delivery", "Tracking"] },
  { id: "o2", seller: "The Studio", avatar: "https://i.pravatar.cc/120?img=53", status: "To review", item: "Handmade ceramic coffee cups, pair of two", image: products[7].image, price: 68, detail: "Delivered Aug 18 · Package signed", actions: ["Contact seller", "Review", "Buy again"] },
  { id: "o3", seller: "Orange Soda", avatar: "https://i.pravatar.cc/120?img=47", status: "To pay", item: "Vintage cream mini bag, easy daily carry", image: products[1].image, price: 128, detail: "Order reserved for 24 hours", actions: ["Contact seller", "Pay now", "Cancel"] }
];
const forSaleItems = [
  { id: "s1", seller: "Wind in Pines", sellerLabel: "Your listing", avatar: "https://i.pravatar.cc/120?img=49", status: "Active", item: products[3].title, image: products[3].image, price: 399, detail: "Listed Aug 24 · 8 views this week", actions: ["Edit listing", "Mark as sold", "Share"] },
  { id: "s2", seller: "Wind in Pines", sellerLabel: "Your listing", avatar: "https://i.pravatar.cc/120?img=49", status: "Active", item: products[4].title, image: products[4].image, price: 168, detail: "Listed Aug 20 · 12 views this week", actions: ["Edit listing", "Pause listing", "Share"] }
];
const soldItems = [
  { id: "d1", seller: "Wind in Pines", sellerLabel: "Your listing", avatar: "https://i.pravatar.cc/120?img=49", status: "Completed", item: products[6].title, image: products[6].image, price: 920, detail: "Buyer: Noah · Delivered Aug 22", actions: ["View details", "Contact buyer", "List again"] },
  { id: "d2", seller: "Wind in Pines", sellerLabel: "Your listing", avatar: "https://i.pravatar.cc/120?img=49", status: "Completed", item: products[5].title, image: products[5].image, price: 299, detail: "Buyer: Emma · Delivered Aug 11", actions: ["View details", "Contact buyer", "List again"] }
];

function accountSidebar() {
  const active = state.accountView;
  return `<aside class="account-sidebar"><div class="account-user"><img class="account-avatar" src="https://i.pravatar.cc/180?img=49" alt="Wind in Pines" /><div><strong>Wind in Pines</strong><span>Trusted member</span></div></div><nav class="account-nav"><button class="account-nav-item ${active === "overview" ? "active" : ""}" data-account-view="overview">${icon("user-round", 18)}<span>My profile</span></button><div class="account-nav-section"><div class="account-nav-label">Activity</div><button class="account-nav-item ${active === "for-sale" ? "active" : ""}" data-account-view="for-sale">${icon("tag", 18)}<span>For sale</span><b>36</b></button><button class="account-nav-item ${active === "sold" ? "active" : ""}" data-account-view="sold">${icon("package-check", 18)}<span>Sold</span><b>128</b></button><button class="account-nav-item ${active === "purchased" ? "active" : ""}" data-account-view="purchased">${icon("shopping-bag", 18)}<span>Purchased</span><b>77</b></button></div><button class="account-nav-item ${active === "saved" ? "active" : ""}" data-account-view="saved">${icon("heart", 18)}<span>Saved items</span><b>60</b></button><div class="account-nav-section"><div class="account-nav-label">Account settings</div><button class="account-nav-item ${active === "details" ? "active" : ""}" data-account-view="details">${icon("id-card", 18)}<span>Personal details</span></button><button class="account-nav-item ${active === "security" ? "active" : ""}" data-account-view="security">${icon("shield-check", 18)}<span>Account &amp; security</span></button><button class="account-nav-item ${active === "addresses" ? "active" : ""}" data-account-view="addresses">${icon("map-pin", 18)}<span>Addresses</span></button></div></nav></aside>`;
}

function accountHeader(title, description, action = "") {
  return `<div class="account-main-head"><div><div class="eyebrow">ACCOUNT CENTER</div><h1>${title}</h1><p>${description}</p></div>${action}</div>`;
}

function orderCard(order) {
  return `<article class="order-card"><div class="order-card-head"><div class="order-seller"><img src="${order.avatar}" alt="${order.seller}" /><strong>${order.seller}</strong><span>${order.sellerLabel || "Verified seller"}</span></div><strong class="order-status">${order.status}</strong></div><div class="order-card-body"><img class="order-image" src="${order.image}" alt="${order.item}" /><div class="order-copy"><h3>${order.item}</h3><p>${order.detail}</p><div class="order-price"><strong>¥${order.price}</strong><span>Qty 1</span></div></div></div><div class="order-card-foot"><button class="subtle-action" data-action="account-order" data-label="More options">More options</button><div class="order-actions">${order.actions.map((action, index) => `<button class="btn ${index === 1 ? "btn-primary" : "btn-outline"}" data-action="account-order" data-label="${action}">${action}</button>`).join("")}</div></div></article>`;
}

function orderPanel(view) {
  const title = view === "sold" ? "Sold orders" : view === "for-sale" ? "Listings & sales" : "Purchased orders";
  const description = view === "sold" ? "Keep track of every item that found a new home." : view === "for-sale" ? "Manage your active listings and incoming offers." : "Track purchases, delivery and after-sales support.";
  const tabsByView = { purchased: ["All", "To pay", "To ship", "To receive", "To review", "Refunds"], "for-sale": ["All", "Active", "Reserved", "Drafts"], sold: ["All", "Completed", "Refunded"] };
  const tabs = tabsByView[view] || tabsByView.purchased;
  const items = view === "for-sale" ? forSaleItems : view === "sold" ? soldItems : orders;
  if (!tabs.includes(state.orderTab)) state.orderTab = "All";
  const filtered = state.orderTab === "All" ? items : items.filter(order => order.status === state.orderTab);
  const list = filtered.length ? filtered.map(orderCard).join("") : `<div class="empty-state"><span>${icon("inbox", 22)}</span><strong>Nothing here yet</strong><p>New activity will appear here when it is ready.</p></div>`;
  return `<section class="account-main">${accountHeader(title, description, `<button class="btn btn-outline" data-account-view="overview">${icon("layout-dashboard", 16)} Overview</button>`)}<div class="order-tabs">${tabs.map(tab => `<button class="order-tab ${state.orderTab === tab ? "active" : ""}" data-order-tab="${tab}">${tab}</button>`).join("")}</div><div class="order-summary"><span>${filtered.length} order${filtered.length === 1 ? "" : "s"} shown</span><button class="summary-filter" data-action="account-filter">${icon("sliders-horizontal", 14)} Filter</button></div><div class="order-list">${list}</div></section>`;
}

function overviewPanel() {
  return `<section class="account-main">${accountHeader("My profile", "A quiet place to manage your details, activity and delivery preferences.", `<button class="btn btn-primary" data-account-view="details">${icon("pencil", 16)} Edit profile</button>`)}<div class="overview-grid"><article class="overview-card overview-card-wide"><div class="overview-card-head"><div><span class="card-kicker">PROFILE COMPLETENESS</span><h2>Almost there</h2></div><strong>82%</strong></div><div class="progress-track"><span style="width:82%"></span></div><p>Add a phone number and a profile bio to make your account feel complete.</p><button class="text-action" data-account-view="details">Complete profile ${icon("arrow-up-right", 14)}</button></article><article class="overview-card"><span class="card-kicker">THIS MONTH</span><strong class="overview-number">12</strong><p>items given a second story</p><button class="text-action" data-account-view="sold">View sold items ${icon("arrow-up-right", 14)}</button></article><article class="overview-card"><span class="card-kicker">SAVED FOR LATER</span><strong class="overview-number">60</strong><p>finds waiting in your saved list</p><button class="text-action" data-account-view="saved">Open saved items ${icon("arrow-up-right", 14)}</button></article></div><div class="recent-section"><div class="recent-head"><h2>Recent orders</h2><button class="text-action" data-account-view="purchased">View all ${icon("arrow-right", 14)}</button></div>${orders.slice(0, 2).map(orderCard).join("")}</div></section>`;
}

function savedPanel() {
  return `<section class="account-main">${accountHeader("Saved items", "Keep the pieces you are not ready to miss.", `<button class="btn btn-outline" data-account-view="purchased">View orders</button>`)}<div class="saved-toolbar"><span>60 saved items</span><button class="summary-filter" data-action="account-filter">${icon("sliders-horizontal", 14)} Recently saved</button></div><div class="product-grid">${products.slice(1, 7).map(productCard).join("")}</div></section>`;
}

function settingsPanel(view) {
  const settings = {
    details: { title: "Personal details", description: "Keep your contact information current across every order.", icon: "id-card" },
    security: { title: "Account & security", description: "Review sign-in methods and account protection at a glance.", icon: "shield-check" },
    addresses: { title: "Addresses", description: "Choose where your next find should arrive.", icon: "map-pin" }
  }[view];
  const content = view === "details" ? `<div class="settings-card"><div class="settings-card-head"><div><span class="card-kicker">YOUR PROFILE</span><h2>Personal details</h2></div><img class="settings-avatar" src="https://i.pravatar.cc/180?img=49" alt="Wind in Pines" /></div><div class="settings-form"><label>Display name<input value="Wind in Pines" /></label><label>Email address<input value="hello@secondstory.demo" /></label><label>Phone number<input value="+86 138 0000 2048" /></label><label>Bio<textarea rows="3">Passing along what I no longer use to people who will.</textarea></label></div><div class="settings-actions"><button class="btn btn-outline" data-account-view="overview">Cancel</button><button class="btn btn-primary" data-action="account-save">Save changes</button></div></div>` : view === "security" ? `<div class="settings-card"><div class="settings-card-head"><div><span class="card-kicker">PROTECTION</span><h2>Account &amp; security</h2></div>${icon("shield-check", 27)}</div><div class="security-list"><div class="security-row"><div><strong>Phone sign-in</strong><span>Verified · last used today</span></div><b class="status-chip success">Protected</b><button class="text-action" data-action="account-save">Manage</button></div><div class="security-row"><div><strong>Password</strong><span>Last updated 3 months ago</span></div><b class="status-chip neutral">Enabled</b><button class="text-action" data-action="account-save">Change</button></div><div class="security-row"><div><strong>New device alerts</strong><span>Get notified when a new device signs in</span></div><label class="mini-toggle"><input type="checkbox" checked /><i></i></label></div></div></div>` : `<div class="settings-card"><div class="settings-card-head"><div><span class="card-kicker">DELIVERY</span><h2>Saved addresses</h2></div><button class="btn btn-primary" data-action="account-add-address">${icon("plus", 15)} Add address</button></div><div class="address-list"><article class="address-card default"><div class="address-line"><strong>Wind in Pines</strong><span class="status-chip success">Default</span></div><p>+86 138 0000 2048</p><p>Room 1204, No. 88 Qingchun Road, Shangcheng District, Hangzhou</p><div><button class="text-action" data-action="account-save">Edit</button><button class="text-action" data-action="account-save">Remove</button></div></article><article class="address-card"><div class="address-line"><strong>Wind in Pines</strong></div><p>+86 138 0000 2048</p><p>Building 3, Lakeside Garden, Binjiang District, Hangzhou</p><div><button class="text-action" data-action="account-save">Edit</button><button class="text-action" data-action="account-save">Set as default</button></div></article></div></div>`;
  return `<section class="account-main">${accountHeader(settings.title, settings.description)}${content}</section>`;
}

function profilePage() {
  let panel;
  if (state.accountView === "overview") panel = overviewPanel();
  else if (["purchased", "sold", "for-sale"].includes(state.accountView)) panel = orderPanel(state.accountView);
  else if (state.accountView === "saved") panel = savedPanel();
  else panel = settingsPanel(state.accountView);
  return shell(`<main class="page-wrap account-page"><div class="account-layout">${accountSidebar()}${panel}</div></main>`, "profile");
}

function loginPage() {
  return shell(`<main class="login-page"><section class="login-card"><div class="login-story"><div class="story-mark"><span class="brand-mark">${icon("repeat-2", 16)}</span>Second Story</div><h1>Make every handoff<br />worth remembering</h1><p>List what you no longer need and meet someone ready to give it a thoughtful next chapter.</p></div><div class="login-form"><h2>Sign in to Second Story</h2><p>Sync your saved items, messages and orders</p><label class="form-label">Phone number</label><div class="input-shell">${icon("smartphone", 15)}<input id="phone-input" placeholder="Enter your phone number" inputmode="tel" /></div><label class="form-label">Verification code</label><div class="code-row"><div class="input-shell">${icon("key-round", 15)}<input id="code-input" placeholder="Enter code" inputmode="numeric" /></div><button class="code-btn" data-action="get-code">Get code</button></div><label class="consent"><input id="consent" type="checkbox" /> <span>I agree to the <a href="#login">Terms</a> and <a href="#login">Privacy policy</a></span></label><button class="login-submit" data-action="login">Sign in</button><div class="login-extra"><a href="#home">Keep browsing</a><a href="#login">Use password instead</a></div></div></section></main>`, "login");
}

function chatPage() {
  const chat = state.chats[state.activeChat];
  return shell(`<main class="page-wrap chat-page"><section class="chat-shell"><aside class="chat-list"><div class="chat-list-head"><h2>Messages</h2><span>3 conversations</span></div><div class="chat-search">${icon("search", 14)}<input placeholder="Search people" /></div>${Object.entries(state.chats).map(([id, item]) => `<button class="chat-item ${id === state.activeChat ? "active" : ""}" data-chat="${id}"><img src="${item.avatar}" alt="${item.name}" /><div class="chat-item-main"><div class="chat-item-top"><strong>${item.name}</strong><span>${item.time}</span></div><p>${item.preview}</p></div></button>`).join("")}</aside><section class="chat-panel"><header class="chat-panel-head"><div class="chat-person"><img src="${chat.avatar}" alt="${chat.name}" /><div><strong>${chat.name}</strong><span>${chat.status}</span></div></div><div class="chat-tools"><button class="icon-btn" title="Voice call">${icon("phone", 15)}</button><button class="icon-btn" title="More actions">${icon("more-horizontal", 16)}</button></div></header><div class="messages"><div class="day-divider">Today 14:32</div>${chat.messages.map(message => `<div class="message ${message.me ? "me" : ""}"><img src="${message.me ? "https://i.pravatar.cc/80?img=49" : chat.avatar}" alt="" /><div class="bubble">${message.text}</div></div>`).join("")}</div><form class="chat-compose" id="chat-form"><button type="button" class="compose-tool" title="Add image">${icon("image-plus", 17)}</button><textarea id="message-input" placeholder="Write a message" rows="1"></textarea><button type="submit" class="send-btn">Send</button></form></section></section></main>`, "chat");
}

function render() {
  const hash = location.hash.replace(/^#/, "") || "home";
  let content;
  if (hash === "home") content = homePage();
  else if (hash === "profile") content = profilePage();
  else if (hash.startsWith("profile/")) { const requestedView = hash.split("/")[1]; if (["overview", "for-sale", "sold", "purchased", "saved", "details", "security", "addresses"].includes(requestedView)) state.accountView = requestedView; content = profilePage(); }
  else if (hash === "login") content = loginPage();
  else if (hash === "chat") content = chatPage();
  else if (hash.startsWith("detail/")) content = detailPage(hash.split("/")[1]);
  else content = homePage();
  document.getElementById("app").innerHTML = content;
  if (window.lucide) window.lucide.createIcons();
  window.scrollTo(0, 0);
}
function toast(message) {
  const el = document.getElementById("toast"); if (!el) return;
  el.textContent = message; el.classList.add("show");
  clearTimeout(window.__toastTimer); window.__toastTimer = setTimeout(() => el.classList.remove("show"), 2200);
}

document.addEventListener("click", event => {
  if (event.target.closest(".heart-btn")) { event.preventDefault(); event.stopPropagation(); toast("Saved to your profile"); return; }
  const quickSearch = event.target.closest("[data-search]");
  if (quickSearch) { event.preventDefault(); applySearch(quickSearch.dataset.search); return; }
  const accountView = event.target.closest("[data-account-view]");
  if (accountView) { state.accountView = accountView.dataset.accountView; state.orderTab = "All"; history.replaceState(null, "", `#profile/${state.accountView}`); render(); return; }
  const orderTab = event.target.closest("[data-order-tab]");
  if (orderTab) { state.orderTab = orderTab.dataset.orderTab; render(); return; }
  const route = event.target.closest("[data-route]");
  if (route && !event.target.closest("[data-action]")) { event.preventDefault(); location.hash = route.dataset.route; return; }
  const category = event.target.closest("[data-category]");
  if (category) { state.activeCategory = category.dataset.category; state.searchQuery = ""; render(); return; }
  const tab = event.target.closest("[data-tab]");
  if (tab) { state.activeTab = tab.dataset.tab; render(); return; }
  const gallery = event.target.closest("[data-gallery]");
  if (gallery) { state.galleryIndex = Number(gallery.dataset.gallery); render(); return; }
  const chat = event.target.closest("[data-chat]");
  if (chat) { state.activeChat = chat.dataset.chat; render(); return; }
  const action = event.target.closest("[data-action]");
  if (!action) return;
  const type = action.dataset.action;
  if (type === "favorite") { state.favorite = !state.favorite; toast(state.favorite ? "Saved to your profile" : "Removed from saved items"); render(); }
  if (type === "card-favorite") { event.stopPropagation(); toast("Saved to your profile"); }
  if (type === "account-order") { toast(`${action.dataset.label} selected (demo)`); }
  if (type === "account-filter") { toast("Filter options are ready (demo)"); }
  if (type === "account-save") { toast("Changes saved (demo)"); }
  if (type === "account-add-address") { toast("Address form opened (demo)"); }
  if (type === "message") { location.hash = "#chat"; toast("Opening your conversation"); }
  if (type === "get-code") { action.textContent = "Sent · 60s"; action.disabled = true; toast("Verification code sent (demo)"); }
  if (type === "logout") { toast("Signed out (demo)"); setTimeout(() => { location.hash = "#login"; }, 500); }
  if (type === "login") { const consent = document.getElementById("consent"); if (!consent || !consent.checked) { toast("Please accept the terms first"); return; } toast("Signed in. Welcome back"); setTimeout(() => { location.hash = "#home"; }, 500); }
  if (type === "comment") { const input = document.getElementById("comment-input"); if (!input || !input.value.trim()) { toast("Write a question first"); return; } state.comments.unshift({ name: "Wind in Pines", avatar: "https://i.pravatar.cc/80?img=49", time: "Just now", text: input.value.trim() }); toast("Question posted"); render(); setTimeout(() => document.getElementById("comments")?.scrollIntoView({ behavior: "smooth" }), 80); }
  if (type === "search") { applySearch(document.getElementById("global-search")?.value || ""); }
  if (type === "clear-search") { applySearch(""); }
});
document.addEventListener("keydown", event => {
  if (event.key !== "Enter" || event.target.id !== "global-search") return;
  event.preventDefault();
  applySearch(event.target.value || "");
});
document.addEventListener("submit", event => {
  if (event.target.id !== "chat-form") return;
  event.preventDefault();
  const input = document.getElementById("message-input"); if (!input || !input.value.trim()) return;
  state.chats[state.activeChat].messages.push({ text: input.value.trim(), me: true }); state.chats[state.activeChat].preview = input.value.trim(); state.chats[state.activeChat].time = "Just now"; render();
  setTimeout(() => { const current = state.chats[state.activeChat]; current.messages.push({ text: "Got it, I will get back to you shortly.", me: false }); current.preview = "Got it, I will get back to you shortly."; render(); }, 700);
});
window.addEventListener("hashchange", render);
render();
