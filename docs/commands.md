# 首听 · 付费播客试听纠偏接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 试听切片

`POST /actions/clip`

请求字段为 episode (str)，series (str)，topic (str)，seconds (int)，active (bool)。首字段 `episode` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `clip_length`、`series_locked`、`unchanged_clip`。

```json
{
  "episode": "a",
  "series": "西岸",
  "topic": "经济",
  "seconds": 40,
  "active": true
}
```

### 检视率标定

`POST /actions/calibrate`

请求字段为 surface (str)，first (int)，examined (list)。首字段 `surface` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注propensities。

常见拒绝代码包括 `insufficient_probes`、`invalid_count`、`not_monotone`。

```json
{
  "surface": "home",
  "first": 100,
  "examined": [
    "50",
    "25"
  ]
}
```

### 投放快照

`POST /actions/expose`

请求字段为 card (str)，surface (str)，episode (str)，session (str)，position (int)。首字段 `card` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注chance、clip_rev、curve_rev。

常见拒绝代码包括 `missing_position`、`unavailable_clip`、`card_reused`、`duplicate_slot`。

```json
{
  "card": "c1",
  "surface": "home",
  "episode": "a",
  "session": "s",
  "position": 1
}
```

### 有效起播

`POST /actions/listen`

请求字段为 card (str)，played (int)，audible (bool)。首字段 `card` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注engaged。

常见拒绝代码包括 `unknown_card`、`replaced_clip`、`bad_duration`。

```json
{
  "card": "c1",
  "played": 8,
  "audible": true
}
```

### 试听重排

`POST /actions/recommend`

请求字段为 shelf (str)，surface (str)，topic (str)，quota (int)。首字段 `shelf` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注scores、picks。

常见拒绝代码包括 `unknown_shelf`、`unmeasured_slots`。

```json
{
  "shelf": "r",
  "surface": "home",
  "topic": "经济",
  "quota": 2
}
```
