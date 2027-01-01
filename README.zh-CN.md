# ten-second-burglar

[English](README.md) · 简体中文

> **翻译说明：** 本页是英文 [README](README.md) 的中文翻译，对应 0.1.1 版（2027-01-01），还没有经过中文母语读者校对。如果两处内容不一致，请以英文版为准。程序的输出和图片目前只有英文。发现翻译问题，欢迎[提 issue](https://github.com/vanthienha199/ten-second-burglar/issues)。
>
> *This page is a translation of the English README (version 0.1.1, 2027-01-01). A native reader should still check it. Where the two differ, the English page counts.*

**看看一个恶意软件包能从你的 Mac 里拿走什么。它只清点敞开着的密钥，什么都不拿，并告诉你每一处怎么锁好。仅支持 macOS。**

2026 年 3 月，一个知名 Python 软件包的一次恶意发布[收集了 SSH 密钥、云服务密钥和 shell 历史记录](https://github.com/BerriAI/litellm/issues/24512)。[gitleaks](https://github.com/gitleaks/gitleaks) 在代码里查找密钥。这个工具清点的是：你的 Mac 上有哪些密钥，对你安装的任何软件包都敞开着。

![终端里画出的一座房子，有八个房间。在这个虚构的主目录里，21 样东西敞开着，4 样锁着](assets/hero.png)

图中是真实的程序，用的是内置的虚构主目录和假密钥。你可以在自己的 Mac 上核对：修复前敞开着 21 样东西，修复后剩 2 样。

## 试一试

你需要一台装有 Apple 命令行工具的 Mac，`git` 和 Python 都来自这套工具。如果还没有，请先运行 `xcode-select --install`。除此之外不会安装任何东西。不支持 Linux 和 Windows。

```bash
git clone https://github.com/vanthienha199/ten-second-burglar && cd ten-second-burglar && ./ten-second-burglar
```

![演示：一个小盗贼走过这座房子的八个房间。在这个虚构的主目录里，有 21 样东西敞开着，修复之后剩 2 样](assets/demo.gif)

这就是演示，由 [scripts/demo.py](scripts/demo.py) 录制。它不会看你的任何文件。等你信任它之后，再运行：

```bash
./ten-second-burglar --real
```

演示里不显示时间，因为其中的停顿只是为了方便观看。`--real` 会显示实际测得的时间。

每次安装新工具之后，再运行一次：[`--before`](#用法) 会显示有什么变化。

## 为什么重要

你用 `npm install` 或 `pip install` 启动的任何东西，都能读到你自己能读的文件。任何没有运行在 Apple 应用沙盒里的应用也是一样，除非 macOS 会先征求你的同意，比如“文稿”文件夹。这个工具会去看这类位置，但只计数。

## 为什么要相信它？

一开始不该相信。所以请自己检查：

1. **读代码。** 程序是[一个文件](burglar.py)，大约 670 行，其中 160 行是位置列表。[启动脚本](ten-second-burglar)有 58 行。
2. **它在沙盒里运行。** 启动脚本使用 macOS 沙盒。规则的第一条是“全部禁止”，之后也从不允许联网或写入。然后程序会自己尝试发送和写入。如果 macOS 没有把两者都拒绝，它就停止。
3. **攻击这个沙盒。** `/usr/bin/python3 scripts/break_out.py` 会用一个恶意程序代替 `burglar.py`，并使用虚构的主目录。它用 15 种方法尝试发送、写入或打开禁止访问的文件，先在沙盒外试一次，再在沙盒里试一次。除了一次域名查询，它只和你自己的 Mac 通信：

```
  THE PROGRAM TRIES TO         FREE       IN THE SANDBOX
  connect over TCP             worked     refused
  start curl                   worked     refused
  open Chrome cookies          worked     refused
  ...
```

（三列的意思是：程序尝试做的事、在沙盒外的结果、在沙盒里的结果。worked 表示成功，refused 表示被拒绝。）

也就是说：不联网，不写文件，除了 Apple 的开发者工具也不启动其他程序。有一类限制是已知的，脚本用两种方式把它显示出来：沙盒里的恶意程序仍然可以向你 Mac 上已经在运行的另一个程序传递信号。`burglar.py` 不会这样做。详见 [SECURITY.md](SECURITY.md#what-the-box-cannot-do)。

## 用法

| 命令 | 作用 |
|---|---|
| `./ten-second-burglar` | 演示 |
| `... --real` | 你自己的主目录：数量、位置，以及每一项的修复方法 |
| `... --real --where` | 同时列出文件名。这份输出请不要给别人看 |
| `... --real --house` | 只显示房子和数量 |
| `... --real --json > before.json` | 把数量保存下来 |
| `... --real --before before.json` | 显示和当时相比有什么变化 |
| `... --places` | 列出每个位置、读取方式，以及是谁报告的 |

修好一处，再运行一次，直到没有你不能接受的东西还敞开着。

`./install.sh` 是可选的。它把两个文件复制到 `~/.local`，`./install.sh --remove` 会删除它们。

## 它读取什么

八个房间，共 29 个位置：SSH 密钥，npm、PyPI、Git 和 GitHub 的令牌，云服务和数据库的登录信息，AI 工具（Claude Code、Codex、Cursor、Gemini CLI）的登录信息和设置，`.env` 文件，shell 文件，浏览器和钱包。每个位置在 [places/](places) 里都有一个小文件，并附有一份公开报告的链接，报告提到了该位置、其中的某个文件，或使用它的程序。

- **文本文件**（例如 `.env`）会被打开。程序必须看到密钥才能计数，看完立即丢弃。
- **SSH 密钥：** 只读前 120 个字节。在现在的密钥格式里，秘密部分在更后面。
- **浏览器、钱包应用和钥匙串**从不打开。程序只看它们是否存在。对于钥匙串、Exodus、Electrum 和九种浏览器，沙盒也会拒绝打开（[列表](SECURITY.md#what-the-box-allows)）。

## 它绝不会做什么

- 绝不显示、保存或发送密钥，哪怕只是一部分。测试会在每个位置放入假密钥，然后在所有输出里查找它们
- 绝不尝试某个密钥是否还能用
- 绝不查看桌面、文稿、下载、iCloud 云盘和应用容器，所以 macOS 应该不会向你弹出权限请求

## 它怎么计数

**敞开（open）** 的意思是：你启动的任何程序现在就能使用它。**锁住（locked）** 的意思是：中间还隔着一个密码短语或者 macOS。一个 `.env` 文件或一个登录文件算一次。在其他位置，同一个密钥不管出现多少次，每个位置只算一次。

我在自己的 Mac（M4，macOS 15.5）上用[这个脚本](scripts/second_source.sh)和其他工具做了对比：

- **SSH 密钥：** `ssh-keygen` 对每个密钥给出的答案都一样。
- **AWS 文件：** `grep` 得到的数量相同。npm、Git 和 GitHub 两边都没有找到任何东西。
- **`.env` 文件：** 结果不同。用 `grep` 查找同样的名称，多找到六个文件。这六个文件里的值都只是 `xxx`，本工具会忽略这类占位内容。

运行一次用了 3 到 5 秒。超过十秒，它就停止查找 `.env` 文件，并说明这一点。更多内容见 [docs/method.md](docs/method.md)。

## 局限

- 它**不**查找恶意软件。没有敞开的东西，不代表安全。
- 它只知道 29 个位置。写在 `notes.txt` 里的密钥它看不到，放在“文稿”里的项目也看不到。小偷也会去那里找。
- 它分不清密钥是已经失效还是仍然有效，也分不清是测试用的还是真正在用的。
- 密码短语能防止小偷复制密钥，但在密钥已加载期间，你运行的程序仍然可能使用它。
- Apple 已把 `sandbox-exec` 标为弃用。我只在 macOS 15.5 上测试过，没有测试 26 和 27。如果沙盒无法启动，就什么都不会运行。
- macOS 27 会阻止其他程序访问某些应用的数据文件夹，Firefox 就是其中之一（[Mozilla 的说明](https://bugzilla.mozilla.org/show_bug.cgi?id=2068208)）。我没有在那里测试过，所以浏览器和钱包的结果可能不同。
- 它不能在另一个沙盒里启动，而有些 AI 编程工具正好使用沙盒。请打开普通的终端。

## 添加一个位置

一个小文件，包含一份公开报告和一个修复方法。[怎么做](CONTRIBUTING.md#add-a-place)。

## 常见问题

**我的文件是私有的（权限 600），这还不够吗？** 不够。它只能挡住其他用户。你安装的软件包是以你的身份运行的。

**它找到了东西，先做什么？** 如果你觉得自己已经被攻击，请在一台干净的电脑上生成新密钥。如果没有，先从 SSH 密钥和云服务密钥开始。

**一个不联网的工具为什么要导入 `socket`？** 为了那一次必须失败的测试连接。它连接的是一个专门留给示例使用的地址。

**可以在公司的电脑上运行吗？** 请先询问。安全软件可能会报告任何访问这些文件的程序。

**它能告诉我某个应用已经在我的 Mac 上做过什么吗？** 不能。它显示的是现在有什么敞开着。它不知道哪些程序读过这些文件，也不检查任何单个应用。

**有类似的工具吗？** 有。[blastradius](https://github.com/howardhsieh/blastradius) 还支持 Linux 和 Windows，并给每个密钥评级，它的演示动画用的也是假的主目录。[gitleaks](https://github.com/gitleaks/gitleaks) 检查的是代码。这里不同的是沙盒，以及内置的、最先运行的假主目录。

**开发时用了 AI 吗？** 用了。这也是你应该亲自攻击沙盒的又一个理由。

## 姐妹项目

[nosy-neighbor](https://github.com/vanthienha199/nosy-neighbor) 显示的是：在 macOS 询问你之前，一个程序能了解到关于你和同一台 Mac 的哪些信息。

## 许可证

[MIT](LICENSE)，Ha Le。发现了漏洞？请看 [SECURITY.md](SECURITY.md)。
