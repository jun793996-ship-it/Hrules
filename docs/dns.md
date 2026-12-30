# DNS 与分流

DNS 与代理路由是两个不同层面：路由规则决定请求最终进入 DIRECT、代理或具体场景；DNS 决定域名通过什么解析路径得到地址。

## Mihomo 客户端 DNS 基线（防 DNS 泄露）

Mihomo 的两个 edition 脚本（`mihomo/editions/hrules-standard.js`、`hrules-strict.js`）和 Clash Verge Rev 全局脚本都会写入 `config["dns"]`，基线如下：

- `enhanced-mode: fake-ip`，`fake-ip-range: 198.18.0.1/16`，`ipv6: false`
- `respect-rules: true` —— DNS 查询也按路由规则走代理链，不再由本机直连解析
- `nameserver: https://1.1.1.1/dns-query, https://dns.google/dns-query` —— 主解析只使用加密 DoH
- `default-nameserver: 223.5.5.5, 119.29.29.29` —— 仅作引导
- `proxy-server-nameserver: https://223.5.5.5/dns-query, https://1.1.1.1/dns-query, https://8.8.8.8/dns-query` —— 仅用于解析节点域名
- `direct-nameserver: 223.5.5.5, 119.29.29.29`，`direct-nameserver-follow-policy: false` —— 直连（大陆）流量的解析

国内 DNS 只出现在引导 / 直连命名空间中：主 `nameserver` 不再使用明文国内 DNS，`respect-rules: true` 保证代理流量的域名解析跟着代理出去。
这样在 bash.ws / bufanche.com 的 DNS 泄露测试里，看到的是海外解析器（Google / Cloudflare），而不是电信 / 阿里 / 腾讯的 DNS。

> 说明：`respect-rules: true` 依赖 `proxy-server-nameserver` 能独立解析节点域名（不走代理，否则会循环）；如果节点域名只能用国内 DNS 解析，请保留 `proxy-server-nameserver` 中的 `https://223.5.5.5/dns-query`。

## 3X-UI Remote Routing

3X-UI 的 `mihomo/hosts/3x-ui/hrules-standard.yaml`、`mihomo/hosts/3x-ui/hrules-strict.yaml`（以及旧路径 `mihomo/hosts/3x-ui.yaml`）在文件顶部带有上面这套 `dns:` 基线。

> 3X-UI 只有在面板里打开 **DNS from remote rules**（`subClashRemoteDNS`）开关时，才会把远程 YAML 里的 `dns` / `sniffer` 合并进最终订阅；开关关闭时 `dns` 键会被静默忽略，客户端仍用默认 DNS，容易泄露。
> 位置：**Settings → Subscription → Clash / Mihomo → DNS from remote rules**。

## Shadowrocket v0.1

Shadowrocket 与 Mihomo 的交付方式不同。Hrules 的 Shadowrocket v0.1 是完整远程配置，因此包含客户端运行所需的 DNS 基线：

- `dns-server = https://223.5.5.5/dns-query,https://1.12.12.12/dns-query`
- `direct-dns-server = 223.5.5.5,119.29.29.29`
- `fallback-dns-server = system`
- `dns-direct-system = false`
- `dns-direct-fallback-proxy = true`
- IPv6 默认关闭

同时不默认加入 `skip-proxy` 或 `proxy-dns-server`，`always-real-ip` 只保留窄范围兼容条目。

这些参数属于 Shadowrocket v0.1 的客户端基线，不代表 Mihomo 也采用相同 DNS 方案。

## 使用原则

1. 中国大陆域名使用适合大陆网络环境的解析路径。
2. 需要代理的国际服务应避免 DNS 路径破坏实际分流结果。
3. DNS 配置必须与客户端能力匹配，不同客户端不能直接复用同一份语法。
4. 最终验证以实际 Connections / 请求命中与出口为准。

## 排查顺序

遇到“节点能测速但网站打不开”时，依次确认：

`域名解析 → 规则命中 → 策略组 → 最终节点 → 实际出口`
