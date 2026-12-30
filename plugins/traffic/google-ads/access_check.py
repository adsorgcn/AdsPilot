#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Google Ads API 权限判定（只判不替做）

三件事，都是判，不替用户点控制台、不替交表、不替验证域名：
  site     判用户的产品站够不够谷歌品牌验证的要求，并给出带值的控制台有序清单与申请表答案槽位
  answers  判 Agent 按槽位写出来的申请表答案是不是按用户成品写的（含产品名、域名、站内功能词，不是模板句）
  tier     用用户自己的凭据打一次真实探针，判 Google Ads API 级别到没到 Basic

用法：
  python3 access_check.py site --url https://example.com/ [--app-name "名字"] [--support-email a@example.com] [--html pages.json] [--apply]
  python3 access_check.py answers --answers draft.json --url https://example.com/ [--app-name "名字"] [--html pages.json] [--apply]
  python3 access_check.py tier [--apply]
  python3 access_check.py --selftest

--html 给本地页：{"homepage": "<html>", "privacy": "<html>", "terms": "<html>"}，不出网就能判；
--apply 才只读 GET 用户的站（site、answers）或只读探针谷歌（tier）。不带 --apply 又没有 --html 时只返回 dry_run 计划。
能不能过是用户与谷歌的事；这里的 pass 只表示按公开要求查到的项都过了。

退出码：0 判定已出（verdict 在 JSON 里，fail 也是 0）；3 带 --apply 时网络或谷歌接口失败；4 凭据缺失或参数错。
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

INTERFACE = "traffic.google-ads.access_check"
UA = "adspilot-access-check/2.3 (+https://github.com/adsorgcn/AdsPilot)"
MAX_BYTES = 2 * 1024 * 1024
SCOPES = ("https://www.googleapis.com/auth/adwords", "https://www.googleapis.com/auth/datamanager")

# 共享主机与公共后缀：首页挂在这些域的子域上，品牌验证看的「顶级私有域」就是用户自己这一截，
# 同类先例（github.io、netlify.app、vercel.app、web.app）过品牌验证偏负，ai.studio 零先例。判不过，不拦。
SHARED_HOSTS = (
    "ai.studio", "run.app", "workers.dev", "pages.dev", "github.io", "gitlab.io", "netlify.app", "vercel.app",
    "web.app", "firebaseapp.com", "appspot.com", "herokuapp.com", "onrender.com", "fly.dev", "railway.app",
    "glitch.me", "repl.co", "replit.app", "wixsite.com", "weebly.com", "wordpress.com", "blogspot.com",
    "notion.site", "carrd.co", "webflow.io", "framer.website", "framer.app", "surge.sh", "azurewebsites.net",
    "cloudfront.net", "amazonaws.com", "hf.space", "streamlit.app", "lovable.app", "myshopify.com",
    "godaddysites.com", "squarespace.com", "strikingly.com", "neocities.org", "deno.dev", "zeabur.app", "koyeb.app",
)
MULTI_SUFFIX = (
    "co.uk", "org.uk", "me.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au", "co.nz", "co.jp", "ne.jp", "or.jp",
    "com.br", "com.cn", "net.cn", "org.cn", "com.hk", "com.tw", "com.sg", "co.kr", "co.in", "co.za", "com.mx",
    "com.ar", "com.tr", "com.my", "com.ph", "com.vn", "co.id", "com.pk", "com.sa", "com.ua", "com.pl", "co.il",
    "com.co", "com.pe", "com.ng", "co.th", "com.bd", "com.ec", "com.uy", "com.ve", "co.ke",
)
FREEMAIL = (
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "icloud.com", "me.com",
    "qq.com", "163.com", "126.com", "foxmail.com", "proton.me", "protonmail.com", "yandex.com", "mail.com",
    "aol.com", "gmx.com", "gmx.net", "zoho.com", "sina.com", "sohu.com",
)
# 模板句库：申请表描述与这些句子的四元词组重合率超过 0.25 判不过。最后一句是 AdsPilot 自己的默认说法，用户也不许照抄。
TEMPLATE_BANK = (
    "We are a digital marketing agency that manages Google Ads campaigns for our clients and we need API access to automate reporting and optimization.",
    "Our tool helps advertisers optimize their Google Ads campaigns by automating bid management, budget allocation and keyword research.",
    "We are building an internal tool to manage our own Google Ads account, pull performance reports and upload offline conversions.",
    "The application is used by our marketing team to create and manage search campaigns, monitor performance and generate reports.",
    "We plan to use the Google Ads API to retrieve campaign statistics, manage keywords and automate routine account management tasks.",
    "Our platform provides an all-in-one solution for small businesses to run and track their online advertising.",
    "This is a reporting dashboard that connects to Google Ads and displays key metrics to our users.",
    "We use AdsPilot to run affiliate search campaigns on our own Google Ads account and reconcile conversions.",
)
GENERIC_PHRASES = ("leading provider", "cutting-edge", "cutting edge", "all-in-one", "best-in-class", "world-class",
                   "we help businesses grow", "state of the art", "state-of-the-art", "one-stop", "next-generation",
                   "revolutionary", "seamlessly", "empower", "行业领先", "一站式", "赋能")
STOPWORDS = set("""a an the and or of to in on for with by from at as is are was were be been being this that these those it its
your you we our us they them their he she his her i my me not no yes do does did done can could will would should may might
more most less least very also just only than then there here where when what which who whom how why all any each other some
such into over under about after before again against between both during few further once out off up down own same so too
s t com www http https page home site web app apps free new get use using used make made like one two three first last
google ads api account accounts campaign campaigns keyword keywords search report reports click clicks data tool tools
privacy policy terms service services contact email about us""".split())
FREE_WORD = re.compile(r"[A-Za-z][A-Za-z0-9'-]{3,}")
CJK_RUN = re.compile(r"[一-鿿]{2,8}")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# 令牌形态的前缀拆开写，免得仓库密钥扫描把这个文件自己当成命中
SECRET_SHAPE = re.compile("(?:ya29\\.|1//0|" + "AI" + "za|" + "sk" + "-|" + "gh" + "p_|xox[abp]-)[A-Za-z0-9_\\-]{12,}|client_secret|refresh_token")
PRIVACY_PAT = re.compile(r"privacy|隐私|datenschutz|confidentialit|privacidad", re.I)
TERMS_PAT = re.compile(r"\bterms\b|\btos\b|条款|服务协议|legal|conditions", re.I)
CONTACT_PAT = re.compile(r"mailto:|contact|联系|support", re.I)


# ------------------------------------------------------------------ html helpers
def strip_tags(html):
    html = re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<style.*?</style>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&nbsp;|&#160;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    return re.sub(r"\s+", " ", text).strip()


def word_count(text):
    return len(re.findall(r"[A-Za-z0-9']+", text)) + len(re.findall(r"[一-鿿]", text)) // 2


def title_of(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    return strip_tags(m.group(1)) if m else ""


def meta_description(html):
    for tag in re.findall(r"<meta\b[^>]*>", html, re.I):
        if re.search(r"""name\s*=\s*["']description["']""", tag, re.I):
            m = re.search(r"""content\s*=\s*["'](.*?)["']""", tag, re.S | re.I)
            if m:
                return re.sub(r"\s+", " ", m.group(1)).strip()
    return ""


def links_of(html):
    out = []
    for m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", html, re.S | re.I):
        attrs, inner = m.group(1), m.group(2)
        h = re.search(r"""href\s*=\s*["']([^"']+)["']""", attrs, re.I)
        if h:
            out.append((h.group(1).strip(), strip_tags(inner)))
    return out


def find_link(links, base, pattern):
    for href, text in links:
        if href.lower().startswith(("javascript:", "#")):
            continue
        if pattern.search(href) or pattern.search(text or ""):
            return urllib.parse.urljoin(base, href)
    return ""


def headings(html):
    return [strip_tags(h) for h in re.findall(r"<h[12][^>]*>(.*?)</h[12]>", html, re.S | re.I)]


def site_terms(parts, app_name="", limit=12):
    """站内高频实词：申请表描述必须用到其中至少两个，这样两个用户的答案不会一样。"""
    counts, order = {}, []
    for weight, text in parts:
        for tok in FREE_WORD.findall(text or ""):
            t = tok.lower().strip("'-")
            if t in STOPWORDS or len(t) < 4:
                continue
            if t not in counts:
                order.append(t)
            counts[t] = counts.get(t, 0) + weight
        for run in CJK_RUN.findall(text or ""):
            if run not in counts:
                order.append(run)
            counts[run] = counts.get(run, 0) + weight
    skip = {tok.lower() for tok in FREE_WORD.findall(app_name or "")}
    order = [t for t in order if t not in skip]
    ranked = sorted(order, key=lambda t: (-counts[t], order.index(t)))
    return ranked[:limit]


# ------------------------------------------------------------------ domain helpers
def host_of(url):
    try:
        return (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def is_ip(host):
    return bool(re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host)) or ":" in host


def registrable(host):
    """返回 (可注册域, 命中的共享主机后缀或 None)。co.uk 这类双段后缀取三段。"""
    host = (host or "").lower().rstrip(".")
    if not host or is_ip(host):
        return None, None
    labels = host.split(".")
    for shared in SHARED_HOSTS:
        if host == shared or host.endswith("." + shared):
            n = len(shared.split("."))
            if len(labels) > n:
                return ".".join(labels[-(n + 1):]), shared
            return host, shared
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTI_SUFFIX:
        return ".".join(labels[-3:]), None
    if len(labels) < 2:
        return None, None
    return ".".join(labels[-2:]), None


def public_host(host):
    if not host or is_ip(host) or host in ("localhost",):
        return False
    return not host.endswith((".local", ".test", ".internal", ".localhost", ".invalid", ".example"))


def email_domain(addr):
    m = EMAIL.fullmatch((addr or "").strip())
    return m.group(0).split("@")[1].lower() if m else ""


# ------------------------------------------------------------------ fetching (only with --apply)
def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.5"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(MAX_BYTES)
        return resp.status, resp.geturl(), raw.decode("utf-8", errors="replace")


def load_pages(args):
    """返回 pages dict 与 live 标志。--html 优先（离线）；--apply 才抓站。"""
    if args.html:
        with open(args.html, encoding="utf-8") as f:
            pages = json.load(f)
        if not isinstance(pages, dict) or not isinstance(pages.get("homepage"), str) or not pages["homepage"].strip():
            raise ValueError("--html 需要 {\"homepage\": \"<html>\", ...}")
        return {k: v for k, v in pages.items() if isinstance(v, str)}, {}, False
    if not args.apply:
        return None, {}, False
    status, final, html = fetch(args.url)
    pages = {"homepage": html}
    meta = {"homepage": {"status": status, "final_url": final}}
    links = links_of(html)
    home_reg, _ = registrable(host_of(final or args.url))
    for key, pat in (("privacy", PRIVACY_PAT), ("terms", TERMS_PAT)):
        target = find_link(links, final or args.url, pat)
        if not target:
            continue
        meta[key] = {"url": target}
        reg, _ = registrable(host_of(target))
        if reg and reg == home_reg:
            try:
                st, fin, body = fetch(target)
                pages[key] = body
                meta[key].update(status=st, final_url=fin)
            except (urllib.error.URLError, OSError, ValueError) as exc:
                meta[key].update(error=str(exc)[:120])
    return pages, meta, True


# ------------------------------------------------------------------ site judgement
def _item(check, status, detail="", fix=""):
    return {"check": check, "status": status, "detail": detail, "fix": fix}


def judge_site(url, pages, meta=None, app_name="", support_email="", live=False):
    meta = meta or {}
    res = []
    home = pages.get("homepage", "")
    text = strip_tags(home)
    words = word_count(text)
    final = (meta.get("homepage") or {}).get("final_url") or url
    host = host_of(final)
    reg, shared = registrable(host)
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    title = title_of(home)
    desc = meta_description(home)
    links = links_of(home)
    privacy_url = (meta.get("privacy") or {}).get("url") or find_link(links, final, PRIVACY_PAT)
    terms_url = (meta.get("terms") or {}).get("url") or find_link(links, final, TERMS_PAT)
    emails = sorted(set(e.lower() for e in EMAIL.findall(home)))

    res.append(_item("https", "pass" if scheme == "https" else "fail", scheme or "no scheme", "" if scheme == "https" else "首页必须是 https"))
    res.append(_item("public_host", "pass" if public_host(host) else "fail", host or "?", "" if public_host(host) else "首页必须是公网可达的域名，不能是 localhost、IP 或内网名"))
    if shared:
        res.append(_item("own_domain", "fail", "%s 是共享主机 %s 的子域" % (host, shared),
                         "品牌验证按顶级私有域看；github.io、netlify.app、vercel.app、web.app 这类子域过验的公开记录偏负，ai.studio 没有先例。绑一个自己的域名再提交；坚持用现在这个也可以，结果自负"))
    else:
        res.append(_item("own_domain", "pass" if reg else "fail", reg or host, "" if reg else "解析不出可注册域"))
    if live:
        st = (meta.get("homepage") or {}).get("status")
        same = registrable(host_of(url))[0] == reg
        ok = st == 200 and same
        res.append(_item("homepage_reachable", "pass" if ok else "fail", "HTTP %s → %s" % (st, final),
                         "" if ok else "首页要 200 且不能跳到别的域"))
    else:
        res.append(_item("homepage_reachable", "skip", "offline（带 --apply 才实际请求）"))
    has_pw = bool(re.search(r"""<input[^>]+type\s*=\s*["']password["']""", home, re.I))
    if has_pw and words < 150:
        res.append(_item("no_login_wall", "fail", "首页是登录页（有密码框，正文 %d 词）" % words, "首页要先说清产品是什么，登录放在二级页或侧栏"))
    elif has_pw:
        res.append(_item("no_login_wall", "warn", "首页有密码框但正文 %d 词" % words, "确认未登录也能看到产品说明"))
    else:
        res.append(_item("no_login_wall", "pass", "无密码框"))
    if not title:
        res.append(_item("title_and_description", "fail", "没有 <title>", "加 title 与 meta description，写产品名与一句话用途"))
    elif not desc:
        res.append(_item("title_and_description", "warn", "title=%s；没有 meta description" % title[:80], "补一句 meta description"))
    else:
        res.append(_item("title_and_description", "pass", "title=%s" % title[:80]))
    if words < 60:
        res.append(_item("describes_product", "fail", "%d words" % words, "首页正文至少 120 词，写清楚产品做什么、给谁用、怎么用到 Google Ads 数据"))
    elif words < 120:
        res.append(_item("describes_product", "warn", "%d words" % words, "再写具体一点，谷歌人审要能看懂这个产品"))
    else:
        res.append(_item("describes_product", "pass", "%d words" % words))
    if app_name:
        norm = re.sub(r"[^a-z0-9一-鿿]", "", app_name.lower())
        hay = re.sub(r"[^a-z0-9一-鿿]", "", (title + " " + text).lower())
        ok = bool(norm) and norm in hay
        res.append(_item("app_name_on_homepage", "pass" if ok else "fail", app_name, "" if ok else "同意屏的应用名必须和首页上的名字一致"))
    else:
        res.append(_item("app_name_on_homepage", "skip", "没给 --app-name（填同意屏用的应用名）"))
    if not privacy_url:
        res.append(_item("privacy_link_on_homepage", "fail", "首页没有隐私政策链接", "首页页脚放一个 Privacy Policy 链接"))
        res.append(_item("privacy_same_domain", "skip", "无隐私链接"))
        res.append(_item("privacy_page_content", "skip", "无隐私链接"))
        res.append(_item("privacy_mentions_google", "skip", "无隐私链接"))
    else:
        res.append(_item("privacy_link_on_homepage", "pass", privacy_url))
        preg, _ = registrable(host_of(privacy_url))
        same = bool(preg) and preg == reg
        res.append(_item("privacy_same_domain", "pass" if same else "fail", preg or privacy_url,
                         "" if same else "隐私政策要放在同一个可注册域下；放别的域就得把那个域也加进 authorized domains 并验证"))
        ptext = strip_tags(pages.get("privacy", ""))
        pwords = word_count(ptext)
        pst = (meta.get("privacy") or {}).get("status")
        if not pages.get("privacy"):
            detail = "隐私页没取到" + ("（HTTP %s）" % pst if pst else "")
            res.append(_item("privacy_page_content", "fail" if (live or same) else "skip", detail, "隐私页要 200 且有实质内容"))
            res.append(_item("privacy_mentions_google", "skip", "无隐私页正文"))
        else:
            has_words = bool(PRIVACY_PAT.search(ptext)) and bool(re.search(r"data|information|数据|信息", ptext, re.I))
            ok = pwords >= 150 and has_words
            res.append(_item("privacy_page_content", "pass" if ok else "fail", "%d words" % pwords,
                             "" if ok else "隐私页至少 150 词，写收集什么、怎么用、怎么删、怎么联系"))
            mg = bool(re.search(r"google", ptext, re.I))
            res.append(_item("privacy_mentions_google", "pass" if mg else "warn", "" if mg else "隐私页没提 Google",
                             "" if mg else "工具会读写用户的 Google Ads 数据，隐私页要写明对 Google 用户数据的使用、存储与删除"))
    if not terms_url:
        res.append(_item("terms_link", "warn", "首页没有服务条款链接", "同意屏的条款是选填，有更稳"))
        res.append(_item("terms_same_domain", "skip", "无条款链接"))
    else:
        res.append(_item("terms_link", "pass", terms_url))
        treg, _ = registrable(host_of(terms_url))
        same = bool(treg) and treg == reg
        res.append(_item("terms_same_domain", "pass" if same else "warn", treg or terms_url, "" if same else "条款页也放同一个域下"))
    sdom = email_domain(support_email)
    has_contact = bool(emails) or any(CONTACT_PAT.search(h) or CONTACT_PAT.search(t or "") for h, t in links)
    if sdom and reg and sdom == reg:
        res.append(_item("contact_on_site", "pass", "support email 与站同域：%s" % sdom))
    elif sdom and sdom in FREEMAIL:
        res.append(_item("contact_on_site", "warn", "support email 是免费邮箱 %s" % sdom, "能用；谷歌的申请表写明偏好公司域名邮箱"))
    elif has_contact:
        res.append(_item("contact_on_site", "pass", "站上有联系方式"))
    else:
        res.append(_item("contact_on_site", "warn", "首页没有联系方式", "页脚放 mailto 或 Contact 页"))
    low = home.lower()
    if "{{" in home or "lorem ipsum" in low:
        res.append(_item("no_placeholders", "fail", "模板占位符或 lorem ipsum 还在", "先把站写完"))
    elif re.search(r"coming soon|under construction|即将上线|建设中", low):
        res.append(_item("no_placeholders", "warn", "首页写着 coming soon / under construction", "人审看到会按未上线处理"))
    else:
        res.append(_item("no_placeholders", "pass", ""))

    facts = {
        "homepage_url": url, "final_url": final, "host": host, "registrable_domain": reg or "", "shared_host": shared or "",
        "title": title, "description": desc, "app_name": app_name, "privacy_url": privacy_url, "terms_url": terms_url,
        "support_email": support_email, "emails_found": emails[:5], "word_count": words,
        "site_terms": site_terms([(3, title), (2, desc), (2, " ".join(headings(home))), (1, text[:4000])], app_name),
    }
    return res, facts


def checklist(facts):
    reg = facts.get("registrable_domain") or facts.get("host") or "<domain>"
    name = facts.get("app_name") or facts.get("title") or reg
    mail = facts.get("support_email") or (facts.get("emails_found") or [""])[0] or "<support email>"
    return [
        {"step": 1, "where": "console.cloud.google.com → 新建项目", "by": "user",
         "value": "项目名建议 %s；这个项目不挂账单账户、不进 300 美元免费试用；和 AI Studio 升级付费用的项目分开" % name},
        {"step": 2, "where": "APIs & Services → Library → Google Ads API → 启用", "by": "user",
         "value": "启用即 Test 级（只能测试账号）"},
        {"step": 3, "where": "Google Auth Platform → Branding", "by": "user",
         "value": {"app_name": name, "user_support_email": mail, "app_home_page": facts.get("homepage_url", ""),
                   "privacy_policy": facts.get("privacy_url", ""), "terms_of_service": facts.get("terms_url", ""),
                   "authorized_domains": [reg], "developer_contact": mail}},
        {"step": 4, "where": "Google Auth Platform → Audience", "by": "user",
         "value": "User type 选 External；点 Publish app 推到 In production"},
        {"step": 5, "where": "Google Auth Platform → Data access → Add or remove scopes", "by": "user",
         "value": list(SCOPES)},
        {"step": 6, "where": "Google Auth Platform → Clients → Create client → Desktop app", "by": "user",
         "value": "下载 JSON；client_id 与 client_secret 存进 DSH 账本或仓库外 0600 文件（GOOGLE_ADS_CLIENT_ID / GOOGLE_ADS_CLIENT_SECRET），不进仓库不进对话"},
        {"step": 7, "where": "search.google.com/search-console", "by": "user",
         "value": "用同一个谷歌账号验证 %s 的所有权：网域资源走 DNS TXT，网址前缀资源走 HTML 文件或 meta 标签；在 Google 买的域名免这一步" % reg},
        {"step": 8, "where": "Google Auth Platform → Branding → Submit for verification", "by": "user",
         "value": "提交品牌验证；人审约 2 到 3 个工作日，回信到 developer contact；被拒把邮件原话贴给 Agent 再判"},
        {"step": 9, "where": "console.cloud.google.com/google/ads-apis/overview → Upgrade access level → Apply for access", "by": "user",
         "value": "Test → Explorer，自动审；表里要写字的地方按 slots 里判过的答案填"},
        {"step": 10, "where": "同一页 → Upgrade access level → Apply for access", "by": "user",
         "value": "品牌验证通过后再点：Explorer → Basic，自动审，通常几分钟"},
        {"step": 11, "where": "本机", "by": "agent",
         "value": "python3 plugins/traffic/google-ads/oauth_helper.py --apply --out-env <仓库外文件>；再 python3 plugins/traffic/google-ads/access_check.py tier --apply"},
    ]


def slots(facts):
    home = facts.get("homepage_url", "")
    mail = facts.get("support_email") or (facts.get("emails_found") or [""])[0]
    return [
        {"slot": "business_and_tool_description", "required": True,
         "constraints": "60 到 250 词；必须出现 app_name 与可注册域名，并用到 site_terms 里至少 2 个词；写清楚谁用、对自己哪个 Google Ads 账号做什么（建搜索系列、拉报表、回传转化、关键词规划）；不写模板句与空话",
         "hint_facts": ["title", "description", "site_terms", "registrable_domain"]},
        {"slot": "company_website", "required": True, "value": home},
        {"slot": "public_homepage_url", "required": True, "value": home, "constraints": "公开可访问，不能是 localhost 或登录后页面"},
        {"slot": "contact_email", "required": True, "value": mail, "constraints": "优先站同域邮箱；免费邮箱能用但偏弱"},
        {"slot": "campaign_types", "required": True, "value": "Search"},
        {"slot": "capabilities", "required": True, "value": ["Campaign Creation", "Campaign Management", "Reporting", "Keyword Planning Services"]},
        {"slot": "external_users", "required": True, "value": "No", "constraints": "只给本人账号用填 No；给客户或别人的账号用填 Yes（谷歌会要求 RMF）"},
        {"slot": "third_party_tool", "required": True, "value": "Yes", "constraints": "AdsPilot 是开源第三方工具，在本人机器上用本人凭据运行，照实填 Yes"},
        {"slot": "google_representative", "required": False, "value": "No"},
    ]


# ------------------------------------------------------------------ answers judgement
def shingles(text, n=4):
    toks = [t.lower() for t in re.findall(r"[A-Za-z0-9']+", text or "")]
    return {" ".join(toks[i:i + n]) for i in range(max(0, len(toks) - n + 1))}


def template_overlap(text):
    mine = shingles(text)
    if not mine:
        return 0.0
    bank = set()
    for s in TEMPLATE_BANK:
        bank |= shingles(s)
    return len(mine & bank) / float(len(mine))


def judge_answers(answers, facts):
    res = []
    facts = facts or {}
    reg = facts.get("registrable_domain") or ""
    app = facts.get("app_name") or ""
    terms = facts.get("site_terms") or []
    required = ("business_and_tool_description", "company_website", "public_homepage_url", "contact_email",
                "campaign_types", "capabilities", "external_users", "third_party_tool")
    missing = [k for k in required if not answers.get(k)]
    res.append(_item("required_slots_filled", "fail" if missing else "pass", ", ".join(missing), "补齐槽位" if missing else ""))
    bad_urls = []
    for k in ("company_website", "public_homepage_url"):
        u = str(answers.get(k) or "")
        h = host_of(u)
        r, _ = registrable(h)
        if not u.lower().startswith("https://") or not public_host(h) or (reg and r != reg):
            bad_urls.append(k)
    res.append(_item("urls_match_site", "fail" if bad_urls else "pass", ", ".join(bad_urls),
                     "两个网址都要是 https 且和判过的站同一个可注册域" if bad_urls else ""))
    desc = str(answers.get("business_and_tool_description") or "")
    n = word_count(desc)
    low = desc.lower()
    anchors = [a for a in (app, reg) if a]
    has_anchor = any(a.lower() in low for a in anchors) if anchors else True
    hits = [t for t in terms if t.lower() in low]
    if not desc:
        res.append(_item("description_specific", "fail", "空", "按 slots 写"))
    else:
        problems = []
        if n < 60 or n > 250:
            problems.append("%d 词（要 60 到 250）" % n)
        if not has_anchor:
            problems.append("没出现产品名或域名")
        if terms and len(hits) < 2:
            problems.append("只用到 %d 个站内词（要至少 2 个）" % len(hits))
        if problems:
            res.append(_item("description_specific", "fail", "；".join(problems), "描述要从这个站的事实写：名字、域名、站上写的功能"))
        elif not terms:
            res.append(_item("description_specific", "warn", "%d 词；没有站内词表可比对（带 --html 或 --apply 取站）" % n, ""))
        else:
            res.append(_item("description_specific", "pass", "%d 词，站内词 %s" % (n, ", ".join(hits[:4]))))
    ratio = template_overlap(desc)
    generic = [g for g in GENERIC_PHRASES if g in low]
    if ratio > 0.25 or generic:
        res.append(_item("description_not_template", "fail", "模板重合 %.2f；空话 %s" % (ratio, ", ".join(generic) or "无"),
                         "删掉套话，换成这个产品自己的话"))
    else:
        res.append(_item("description_not_template", "pass", "模板重合 %.2f" % ratio))
    cdom = email_domain(str(answers.get("contact_email") or ""))
    if cdom and reg and cdom == reg:
        res.append(_item("contact_email_domain", "pass", cdom))
    elif cdom in FREEMAIL:
        res.append(_item("contact_email_domain", "warn", cdom, "能用；有站同域邮箱更稳"))
    elif cdom:
        res.append(_item("contact_email_domain", "pass", cdom))
    else:
        res.append(_item("contact_email_domain", "fail", "不是有效邮箱", "填一个能收信的邮箱"))
    caps = answers.get("capabilities") or []
    caps = caps if isinstance(caps, list) else [str(caps)]
    kp = any("keyword planning" in str(c).lower() for c in caps)
    res.append(_item("capabilities_consistent", "pass" if kp else "warn", ", ".join(map(str, caps)),
                     "" if kp else "选品用 KeywordPlanIdeaService，建议勾 Keyword Planning Services"))
    ct = str(answers.get("campaign_types") or "")
    res.append(_item("campaign_types_search", "pass" if "search" in ct.lower() else "warn", ct, "" if "search" in ct.lower() else "AdsPilot 只做 Search"))
    flags_bad = [k for k in ("external_users", "third_party_tool") if str(answers.get(k)) not in ("Yes", "No")]
    res.append(_item("flags_literal", "fail" if flags_bad else "pass", ", ".join(flags_bad), "只能填 Yes 或 No" if flags_bad else ""))
    blob = json.dumps(answers, ensure_ascii=False)
    leak = bool(SECRET_SHAPE.search(blob))
    res.append(_item("no_secrets_in_answers", "fail" if leak else "pass", "出现令牌形态" if leak else "", "答案里不放任何密钥" if leak else ""))
    return res


# ------------------------------------------------------------------ tier probe
def classify(step1_err, step2_err):
    """step1 = 查 customer；step2 = generateKeywordIdeas。每个参数是 None（成功）或 (status, body) 字符串对。"""
    def has(err, token):
        return err is not None and token in (err[1] or "")

    def unauthorized(err):
        return err is not None and (err[0] in (401,) or "invalid_grant" in (err[1] or "") or "UNAUTHENTICATED" in (err[1] or ""))

    if unauthorized(step1_err):
        return "credentials"
    if step1_err is not None:
        if has(step1_err, "DEVELOPER_TOKEN_NOT_APPROVED") or has(step1_err, "DEVELOPER_TOKEN_PROHIBITED"):
            return "test"
        return "unknown"
    if step2_err is None:
        return "basic_or_above"
    if has(step2_err, "DEVELOPER_TOKEN_NOT_APPROVED"):
        return "explorer"
    if unauthorized(step2_err):
        return "credentials"
    return "unknown"


LEVEL_NEXT = {
    "basic_or_above": "回到 BOOK.md M0_SETUP 第 7 步 Preflight，或直接进 M1。",
    "explorer": "投放与报表可以先跑（每天 2880 次）；关键词规划等 Basic。按清单第 8 到 10 步：品牌验证通过后在概览页 Apply for access 升 Basic。",
    "test": "这个项目还是 Test 级：按清单第 9 步在概览页先申请 Explorer。",
    "credentials": "刷新令牌或客户端不对：按清单第 6 与 11 步重做桌面客户端与 oauth_helper.py --apply。",
    "unknown": "探针没分出级别：把 error_summary 原话贴给 Agent。",
}


def probe_tier(client):
    from gads_api import GadsError  # noqa: E402
    res = []
    step1 = step2 = None
    info = {}
    try:
        rows = client.search("SELECT customer.id, customer.currency_code, customer.test_account FROM customer")
        c = (rows[0].get("customer") if rows else {}) or {}
        info = {"currency": c.get("currencyCode", ""), "test_account": bool(c.get("testAccount"))}
        res.append(_item("account", "pass", "currency=%s test_account=%s" % (info["currency"], info["test_account"])))
    except GadsError as exc:
        step1 = (exc.status, exc.body)
        res.append(_item("account", "fail", client.error_summary(exc)[:200]))
    except urllib.error.HTTPError as exc:
        step1 = (exc.code, exc.read().decode("utf-8", "ignore")[:400])
        res.append(_item("account", "fail", "token endpoint HTTP %s" % exc.code))
    if step1 is None:
        try:
            body = {"language": client.language_constant("en"), "geoTargetConstants": [client.geo_constant("US")],
                    "keywordPlanNetwork": "GOOGLE_SEARCH", "pageSize": 1, "keywordSeed": {"keywords": ["example"]}}
            client.call(":generateKeywordIdeas", body)
            res.append(_item("planning_service", "pass", "KeywordPlanIdeaService 200"))
        except GadsError as exc:
            step2 = (exc.status, exc.body)
            res.append(_item("planning_service", "fail", client.error_summary(exc)[:200]))
    else:
        res.append(_item("planning_service", "skip", "账号查询没过"))
    level = classify(step1, step2)
    return level, res, info


# ------------------------------------------------------------------ output
def summarize(results):
    return {k: sum(1 for r in results if r["status"] == k) for k in ("pass", "warn", "fail", "skip")}


def verdict_of(summary):
    return "fail" if summary["fail"] else ("warn" if summary["warn"] else "pass")


def dry(action, extra=None):
    out = {"interface": INTERFACE, "dry_run": True, "action": action}
    out.update(extra or {})
    return out


def run_site(args):
    pages, meta, live = load_pages(args)
    if pages is None:
        return dry("site", {"next": "带 --html pages.json 离线判，或带 --apply 只读抓站"}), 0
    results, facts = judge_site(args.url, pages, meta, args.app_name or "", args.support_email or "", live)
    summary = summarize(results)
    out = {"type": "adspilot.access_check", "kind": "site", "mode": "live" if live else "offline", "verdict": verdict_of(summary),
           "results": results, "summary": summary, "facts": facts, "checklist": checklist(facts), "slots": slots(facts),
           "next": "fail 项改完再跑一次；全过后按 checklist 自己到控制台点，表里的字按 slots 写好用 answers 判" if summary["fail"]
           else "按 checklist 自己到控制台点；表里的字按 slots 写好用 answers 判；能不能过是谷歌审"}
    return out, 0


def run_answers(args):
    with open(args.answers, encoding="utf-8") as f:
        answers = json.load(f)
    if not isinstance(answers, dict):
        raise ValueError("--answers 需要 JSON 对象")
    facts = {"app_name": args.app_name or ""}
    mode = "offline"
    if args.url:
        h = host_of(args.url)
        facts.update(homepage_url=args.url, host=h, registrable_domain=registrable(h)[0] or "")
    pages, meta, live = (None, {}, False)
    if args.html or (args.apply and args.url):
        pages, meta, live = load_pages(args)
    if pages:
        _, site_facts = judge_site(args.url or "", pages, meta, args.app_name or "", args.support_email or "", live)
        facts.update(site_facts)
        mode = "live" if live else "offline"
    results = judge_answers(answers, facts)
    summary = summarize(results)
    out = {"type": "adspilot.access_check", "kind": "answers", "mode": mode, "verdict": verdict_of(summary),
           "results": results, "summary": summary,
           "facts": {k: facts.get(k, "") for k in ("homepage_url", "registrable_domain", "app_name", "site_terms")},
           "next": "fail 项按 fix 改完再判" if summary["fail"] else "答案可以照填；能不能过是谷歌审"}
    return out, 0


def run_tier(args):
    from gads_api import Client  # noqa: E402
    client = Client()
    if not args.apply:
        return dry("tier", {"needs_env": ["GOOGLE_ADS_CLIENT_ID", "GOOGLE_ADS_CLIENT_SECRET", "GOOGLE_ADS_REFRESH_TOKEN", "GOOGLE_ADS_CUSTOMER_ID"],
                            "missing_env": client.missing, "next": "带 --apply 用这些凭据打一次只读探针（1 次账号查询 + 1 次关键词规划）"}), 0
    if client.missing:
        return {"error": "missing env: %s" % ", ".join(client.missing)}, 4
    try:
        level, results, info = probe_tier(client)
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as exc:
        return {"error": "probe failed: %s" % str(exc)[:200]}, 3
    summary = summarize(results)
    out = {"type": "adspilot.access_check", "kind": "tier", "mode": "live", "verdict": "pass" if level == "basic_or_above" else "fail",
           "level": level, "results": results, "summary": summary, "facts": info, "next": LEVEL_NEXT[level]}
    return out, 0


# ------------------------------------------------------------------ selftest
GOOD_HOME = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Lumen Keyword Desk for Google Ads</title>
<meta name="description" content="Lumen Keyword Desk plans search campaigns for small ecommerce stores from their own Google Ads account."></head>
<body><h1>Lumen Keyword Desk</h1><p>%s</p>
<footer><a href="/privacy">Privacy Policy</a> · <a href="/terms">Terms of Service</a> · <a href="mailto:hello@lumendesk.example">Contact</a></footer></body></html>"""
GOOD_PRIVACY = "<html><head><title>Privacy Policy</title></head><body><h1>Privacy Policy</h1><p>%s</p></body></html>"


def _fill(sentence, n):
    return " ".join([sentence] * n)


def selftest():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ok = True
    # 1 可注册域
    cases = {"www.example.com": ("example.com", None), "shop.example.co.uk": ("example.co.uk", None),
             "myapp.ai.studio": ("myapp.ai.studio", "ai.studio"), "svc-abc.a.run.app": ("a.run.app", "run.app"),
             "x.y.github.io": ("y.github.io", "github.io"), "127.0.0.1": (None, None), "localhost": (None, None)}
    for host, want in cases.items():
        got = registrable(host)
        ok &= got == want
        if got != want:
            print("registrable(%s)=%s want %s" % (host, got, want))
    # 2 合格站 pass
    body = _fill("The desk reads your own campaign performance, proposes exact and phrase match keywords for your product catalog, "
                 "builds paused search campaigns for review, and uploads reconciled conversions back to your account.", 5)
    priv = _fill("We collect the Google Ads account data you authorize, store it only on your machine, use it to build reports, "
                 "and delete it when you revoke access. Contact us to request deletion.", 8)
    pages = {"homepage": GOOD_HOME % body, "privacy": GOOD_PRIVACY % priv, "terms": "<html><title>Terms</title><body>Terms of Service text here.</body></html>"}
    res, facts = judge_site("https://www.lumendesk.example/", pages, {}, "Lumen Keyword Desk", "hello@lumendesk.example")
    s = summarize(res)
    pub = [r for r in res if r["check"] == "public_host"][0]
    ok &= pub["status"] == "fail" and s["fail"] == 1  # .example 是保留后缀，只有这一项该 fail
    res2, facts2 = judge_site("https://www.lumendesk.co/", pages, {}, "Lumen Keyword Desk", "hello@lumendesk.co")
    s2 = summarize(res2)
    ok &= verdict_of(s2) == "pass" and facts2["registrable_domain"] == "lumendesk.co" and "catalog" in facts2["site_terms"]
    if verdict_of(s2) != "pass":
        print(json.dumps([r for r in res2 if r["status"] in ("fail", "warn")], ensure_ascii=False))
    # 3 ai.studio 子域 own_domain fail；登录页 fail；无隐私链接 fail
    r3, _ = judge_site("https://lumen.ai.studio/", pages, {}, "Lumen Keyword Desk", "")
    ok &= any(r["check"] == "own_domain" and r["status"] == "fail" for r in r3)
    login = {"homepage": "<html><title>Sign in</title><body><form><input type=\"password\"></form><a href=\"/privacy\">Privacy</a></body></html>", "privacy": GOOD_PRIVACY % priv}
    r4, _ = judge_site("https://login.lumendesk.co/", login, {}, "", "")
    ok &= any(r["check"] == "no_login_wall" and r["status"] == "fail" for r in r4)
    nopriv = {"homepage": (GOOD_HOME % body).replace('<a href="/privacy">Privacy Policy</a> · ', "")}
    r5, _ = judge_site("https://www.lumendesk.co/", nopriv, {}, "Lumen Keyword Desk", "")
    ok &= any(r["check"] == "privacy_link_on_homepage" and r["status"] == "fail" for r in r5)
    # 4 清单与槽位带值
    cl = checklist(facts2)
    ok &= cl[2]["value"]["authorized_domains"] == ["lumendesk.co"] and cl[4]["value"] == list(SCOPES) and len(slots(facts2)) == 9
    # 5 答案：模板句 fail，具体描述 pass
    template = {"business_and_tool_description": TEMPLATE_BANK[1] + " " + TEMPLATE_BANK[2] + " " + TEMPLATE_BANK[4],
                "company_website": "https://www.lumendesk.co/", "public_homepage_url": "https://www.lumendesk.co/",
                "contact_email": "hello@lumendesk.co", "campaign_types": "Search",
                "capabilities": ["Campaign Creation", "Reporting", "Keyword Planning Services"], "external_users": "No", "third_party_tool": "Yes"}
    a1 = judge_answers(template, facts2)
    ok &= any(r["check"] == "description_not_template" and r["status"] == "fail" for r in a1)
    specific = dict(template, business_and_tool_description=(
        "Lumen Keyword Desk (lumendesk.co) is run by one store owner for a single Google Ads account. It reads the catalog of the "
        "store, proposes exact and phrase match keywords, builds paused search campaigns the owner reviews before enabling, pulls "
        "daily performance into a local ledger, and uploads reconciled conversions. Nobody outside the store uses it, no data "
        "leaves the owner's machine, and keyword planning requests are limited to the owner's own product lines."))
    a2 = judge_answers(specific, facts2)
    ok &= verdict_of(summarize(a2)) == "pass"
    if verdict_of(summarize(a2)) != "pass":
        print(json.dumps([r for r in a2 if r["status"] in ("fail", "warn")], ensure_ascii=False))
    leak = dict(specific, contact_email="x@gmail.com", external_users="maybe")
    a3 = judge_answers(leak, facts2)
    ok &= any(r["check"] == "flags_literal" and r["status"] == "fail" for r in a3) and any(r["check"] == "contact_email_domain" and r["status"] == "warn" for r in a3)
    # 6 探针分级
    na = (403, '{"error":{"details":[{"errors":[{"errorCode":{"authorizationError":"DEVELOPER_TOKEN_NOT_APPROVED"}}]}]}}')
    ok &= classify(None, None) == "basic_or_above" and classify(None, na) == "explorer" and classify(na, None) == "test"
    ok &= classify((401, '{"error":"invalid_grant"}'), None) == "credentials" and classify(None, (500, "boom")) == "unknown"
    print("access_check selftest: registrable=7 site=pass/shared/login/noprivacy checklist=11 slots=9 answers=template/specific/flags tier=5 -> %s" % ("OK" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("kind", nargs="?", choices=("site", "answers", "tier"))
    p.add_argument("--url")
    p.add_argument("--app-name", default="")
    p.add_argument("--support-email", default="")
    p.add_argument("--html")
    p.add_argument("--answers")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--selftest", action="store_true")
    args = p.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.kind:
        print(__doc__)
        return 4
    try:
        if args.kind == "site":
            if not args.url and not args.html:
                raise ValueError("site 需要 --url（或 --html 离线页）")
            if not args.url:
                args.url = "https://offline.invalid/"
            out, rc = run_site(args)
        elif args.kind == "answers":
            if not args.answers:
                raise ValueError("answers 需要 --answers draft.json")
            out, rc = run_answers(args)
        else:
            out, rc = run_tier(args)
    except (urllib.error.URLError, OSError) as exc:
        if isinstance(exc, FileNotFoundError):
            print(json.dumps({"error": "file not found: %s" % exc.filename}, ensure_ascii=False))
            return 4
        print(json.dumps({"error": "network: %s" % str(exc)[:200]}, ensure_ascii=False))
        return 3
    except (ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)[:200]}, ensure_ascii=False))
        return 4
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main())
