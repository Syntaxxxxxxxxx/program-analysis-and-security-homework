# -*- coding: utf-8 -*-
"""Chinese prose for the course report. Each value is a list of blocks:
("p", text) paragraph, ("h3", text) sub-heading, ("fig", path, caption), ("tbl", name), ("code", text)."""

S = {}

S["设计环境"] = [
    ("p", "操作系统与运行环境：Ubuntu 24.04 LTS（x86_64，Linux 远程虚拟机）；编译器 GCC 13.3.0；脚本语言 Python 3.12。为在 Linux 上构建与分析 FreeBSD 项目，额外安装了 libmd-dev、libbsd-dev 与 libsamplerate0-dev。"),
    ("p", "静态分析工具与关键配置：（1）Cppcheck 2.13.0，参数为 --enable=warning,portability,style --inconclusive --force -j4，对三个仓库进行全量扫描；（2）GCC 13.3.0 静态分析器（-fanalyzer -c -O0 -o /dev/null），分别在 BSD 兼容头文件与宏配置下对 cpdup（5 个源文件）、ctm/ctm_rmail（7 个源文件）与 virtual_oss（virtual_format.c，补充 AFMT_* 占位宏）运行。需要特别指出，GCC 13 中若使用 -fsyntax-only 会跳过部分分析通道导致零告警，必须使用 -c -o /dev/null 才会完整执行 -fanalyzer。"),
    ("p", "大语言模型与智能体：使用 Antigravity 编程智能体（底层为 Google Gemini 系列模型）。AI 参与了部分辅助代码编写（静态分析批处理脚本、报告自动生成脚本、cpdup HC 协议故障注入 PoC 脚本）、论文全文检索以及初稿起草；所有分析结论、工具输出和实验数据均对照源码与真实运行结果逐条核验。"),
]

S["静态分析工具选择"] = [
    ("p", "Cppcheck 2.13.0 是面向 C/C++ 的开源静态分析器，通过词法/语法分析构建 AST 与符号数据库，再执行值流（value flow）检查，可在不完整构建信息下工作，适合依赖 FreeBSD 专有头文件的项目。其强项在于发现未初始化变量、格式串类型不匹配、内存泄漏、可疑空指针检查等，并给出精确行号以便与工作簿中的 Line_Number 对齐。"),
    ("p", "GCC 13.3.0 -fanalyzer 是编译器内置的路径敏感符号执行分析器，能够跨基本块与有限的函数边界追踪内存分配、空指针解引用、文件描述符泄漏与缓冲区溢出，并直接输出对应的 CWE 编号与事件路径。在本次实验中，它与 Cppcheck 形成了良好互补。"),
    ("p", "两款工具的共同局限在于：不理解项目的信任模型（如 cpdup 远程从端协议中路径由已通过 SSH 认证的对端指定），也不理解跨函数调用约定（如 virtual_oss 中 format_export 的长度前提由调用者保证），且对外部 shell 命令语义（如 popen）缺乏污点建模。因此，“工具无告警”不能直接视为误报，“工具有告警”也需人工确认可达性。本报告将“工具是否命中”与“人工最终核验结论”严格分开记录。"),
]

S["案例选择与项目版本"] = [
    ("p", "选样依据：课程提供的 Candidate.xlsx 共包含 300 条候选案例、覆盖 30 个开源项目，所有条目的模型评估严重度均为“高”，置信度分布在 8–10。为了能够在完整阅读源码的前提下结合静态分析与动态 PoC 给出可信结论，本次选取了体量适中、可在 Linux 上构建或解析的三个 C 语言用户态项目：virtual_oss（7 条）、cpdup（12 条）与 ctm（5 条），共 24 条（工作簿 ID 1–7 与 283–299），覆盖 3 个项目，满足课程“20 个以上、至少 2 个项目”的要求。未选择 uefi-edk2、drm-kmod 等超大体量内核/固件项目，是因为其构建与运行环境依赖重，在有限时间内难以逐条复核。"),
    ("p", "选样局限说明：该抽样偏向用户态 C 工具，不代表工作簿中内核驱动与固件项目的缺陷分布，所得确认率不应外推至全部 300 条候选。"),
    ("tbl", "versions"),
    ("p", "版本说明：分析全部基于工作簿“项目版本”表记录的 snapshot_hash（克隆后执行 git checkout 固定到对应提交），未使用上游最新提交。部分条目的 file_path 带有扫描机本地前缀 /home/nfs/d2023-ch/freeBSD/<project>/，本报告已统一规范化为仓库内相对路径。经核对，ID 1 与 ID 5、ID 6 与 ID 7 分别指向同一行代码，且 ID 1、6 的函数名与实际源码不一致，核验时均以快照中的真实代码为准。"),
]

S["代表性案例的分析过程"] = [
    ("p", "下面以 ID 286（ctm 项目，ctm/ctm.c 第 214 行 Proc 函数）为例展示完整核验流程。"),
    ("p", "1. 案例背景。ID 286 位于 ctm/ctm.c:214 的 Proc 函数，程序应满足的安全不变量是：处理压缩的 delta 文件时，传给系统的解压命令只能读取指定文件，不能因文件名包含特殊字符而改变命令语义或执行额外命令。"),
    ("p", "2. 分析设置。仓库 freebsd/ctm，固定提交 5b03b488909520be7ae63582ba5639647bb8bb65（2023-04-25）。先后使用 Cppcheck 2.13.0 全量扫描、GCC 13.3.0 -fanalyzer（-c -O0）分析 ctm.c，并使用 GCC + libmd + libbsd 编译生成可执行文件进行隔离动态验证。"),
    ("p", "3. 工具结果。Cppcheck 仅在 ctm.c:211 报告一条风格/兼容性告警 allocaCalled（提示 alloca 已过时），未报告命令注入；GCC -fanalyzer 在 main 处报告了若干 CWE-690/CWE-775 告警，但也未在 Proc 第 214 行命中命令注入。这表明两款通用 C 静态分析器均缺乏针对 popen 拼接字符串的 CWE-78 建模。"),
    ("p", "4. 人工核验。阅读 ctm/ctm.c:205-225 可知，当 filename 以 .gz 或 .Z 结尾时，代码通过 p = alloca(20 + strlen(filename)) 分配栈空间，随后 strcpy(p, \"gunzip < \")、strcat(p, filename)，最后执行 popen(p, \"r\")。缓冲区长度计算本身充足（前缀 9 字节加终止符 1 字节，小于 20），不存在溢出；但 popen 内部通过 /bin/sh -c 执行命令字符串，filename 未做引号包裹或元字符转义。在第 4 章的隔离验证中，传入正常文件名 ok.gz 不会产生副作用；传入 'x;touch marker;.gz' 则成功执行了额外的 touch marker 命令并生成 0 字节文件 marker。"),
    ("p", "5. 最终判断。确认存在真实漏洞，主 CWE 为 CWE-78（OS 命令注入）。若文件名仅由本地用户手动输入则风险有限；若自动化脚本将不可信目录中的文件名传给 ctm 处理，则会造成任意命令执行。修复建议：避免使用 popen，改用 fork() + execvp(\"gunzip\", ...) 并重定向管道，或严格转义参数。"),
]

S["静态分析结果与案例核验"] = [
    ("p", "表 3-1 按课程要求汇总 24 个案例的核验结果，保留原始 Instance ID 与固定提交快照的永久链接。1 表示确认并给出主 CWE 编号，0 (False Positive) 表示误报，N/A 表示证据不足。"),
    ("tbl", "results"),
    ("p", "表 3-2 给出各案例的代码位置、Cppcheck 与 GCC -fanalyzer 在目标行附近（±3 行）的检出情况以及人工判断依据。"),
    ("tbl", "evidence"),
    ("p", "结果统计：在 24 个高置信度（8–10）候选案例中，确认真实缺陷 3 个（12.5%），分别为 ID 286（CWE-78，OS 命令注入）、ID 287（CWE-120，栈缓冲区溢出）和 ID 295（CWE-690，未检查返回值导致的空指针解引用，亦属 CWE-476 空指针解引用范畴）；误报 20 个（83.3%）；证据不足 1 个（4.2%，ID 290）。按项目统计：virtual_oss 7 条全为误报，cpdup 12 条中确认 1 条、不确定 1 条、误报 10 条，ctm 5 条中确认 2 条、误报 3 条。"),
    ("fig", "fig_results.png", "图 3-1 各项目的核验结果分布"),
    ("p", "表 3-3 对比了两款静态分析工具在三个项目上的总体告警数与对 3 个确认漏洞的命中情况，如图 3-2 所示。可以看到，Cppcheck 共产生 169 条原始告警（多数为风格/未使用函数提示），未命中任何确认漏洞；GCC -fanalyzer 仅产生 30 条告警，但精准命中了 ID 295（src/hcproto.c:775，CWE-690），说明路径敏感分析在资源/空指针类缺陷上具有明显优势。"),
    ("tbl", "tools"),
    ("fig", "fig_tools.png", "图 3-2 Cppcheck 与 GCC -fanalyzer 在三个项目上的告警数量对比"),
    ("p", "以下选取 7 个代表性案例进一步剖析分类依据以及工具与人工的判断分歧："),
    ("p", "（1）ID 286（ctm，确认，CWE-78）：两款静态工具均未告警，但人工代码审查与动态验证均确认成立。分歧原因是 Cppcheck 与 GCC -fanalyzer 均不对 popen 的 shell 命令拼接进行污点分析。"),
    ("p", "（2）ID 287（ctm，确认，CWE-120）：宏 mk_delta_name 使用无界 sprintf 写入 char[PATH_MAX]（4096 字节）。Cppcheck 未命中，GCC 在同文件 207 行捕获了另一处 -Wformat-overflow= 告警，但未展开追踪 -d 命令行参数的长度；通过 AddressSanitizer 传入超长 -d 参数成功复现了栈缓冲区溢出（第 4 章）。实际风险取决于部署者是否限制 -d 路径长度。"),
    ("p", "（3）ID 295（cpdup，确认，CWE-690 / CWE-476）：open 成功后 fdp = malloc(sizeof(int)) 未检查返回值即解引用写 *fdp = fd（775 行）。Cppcheck 未告警，而 GCC -fanalyzer（-c -O0）精准报出 [-Wanalyzer-possible-null-dereference] [CWE-690]，同时指出失败路径存在文件描述符泄漏。通过 LD_PRELOAD 故障注入已复现 SIGSEGV。"),
    ("p", "（4）ID 283（ctm，误报）：模型怀疑 decode_line 写出越界。但追踪调用点 read_piece 可知输入缓冲 line[200] 最多 199 字符，base64 解码输出不超过 150 字节，严格小于 out_buf[200]。此类跨函数尺寸不变量是 LLM 与局部检查器共同的误报重灾区。"),
    ("p", "（5）ID 1/5/6/7（virtual_oss，误报）：4 个条目实为两处重复行（virtual_main.c:756 与 948），声明栈上变长数组 int64_t temp[MAX_FRAME * pvc->channels]。核对源码得 MAX_FRAME = 1024，channels 受 vclient_setup_buffers 与 VMAX_CHAN=64 约束，最大约 512 KiB，在常见线程栈范围内。虽缺少显式栈上限检查，但不构成可触发的栈溢出。"),
    ("p", "（6）ID 2（virtual_oss，误报）：format_export 使用 dst != end 作为循环终止条件，表面看极易越界；但核对全部三处调用点（virtual_main.c:740、806 与 virtual_oss.c:856）均保证 len 为样本字节数的整数倍。建议防御性改为 dst < end，但当前代码不可触发。"),
    ("p", "（7）ID 290（cpdup，证据不足，N/A）：rc_mknod 允许按对端提供的 mode 和 rdev 创建设备节点。与 ID 288（lchown）相比，mknod 创建设备节点的风险在从端以 root 运行时尤为敏感，且仓库文档未明确规定是否允许对端低信任部署。因缺失部署信任模型这一关键事实，审慎判定为 N/A。"),
]

S["遇到的问题与解决方案"] = [
    ("p", "（1）GCC -fanalyzer 在 -fsyntax-only 下静默跳过检查。初版实验中对 cpdup 运行 gcc -fanalyzer -fsyntax-only 得到 0 条告警，一度误以为分析器未能发现 ID 295。复核时用最小空指针测试样例验证，发现必须改用 -c -O0 -o /dev/null 才会触发分析通道。修正后立刻在 cpdup、ctm 上分别得到 11 条与 19 条有效告警，并精准命中了 ID 295（CWE-690）。"),
    ("p", "（2）FreeBSD 项目在 Linux 上的构建兼容问题。cpdup 借助仓库自带的 GNUmakefile 与 libbsd（-isystem /usr/include/x86_64-linux-gnu/bsd -DLIBBSD_OVERLAY）顺利编译；ctm 安装 libmd-dev 与 libbsd-dev 并添加 -include bsd/stdlib.h 与 -include sys/file.h 后顺利编译；virtual_oss 依赖 libsamplerate0-dev 及 FreeBSD 的 cuse.h、AFMT_S24/S32 音频格式宏，安装 libsamplerate0-dev 并补充 AFMT_* 占位宏后成功完成了 virtual_format.c 的 GCC -fanalyzer 分析（0 条告警），但 virtual_main.c 因强依赖 FreeBSD cuse 内核接口未能完整编译运行 GCC -fanalyzer，这是本实验保留的技术限制。"),
    ("p", "（3）cpdup 远程协议触发困难。初版尝试启动 ID 295 动态 PoC 时，因 hc_connect 固定调用 /usr/bin/ssh 且容器内无 sshd 而放弃。后续深入阅读 src/hclink.h 与 src/hcproto.h，发现 cpdup -S 直接在标准输入/输出（fd 0/1）上运行 HC 二进制协议（hc_slave(0, 1)），遂编写 Python 客户端直接发送 HC_HELLO 与 HC_OPEN 报文并配合 LD_PRELOAD 故障注入，在无需 sshd 的前提下稳定复现了 SIGSEGV。"),
    ("p", "（4）工作簿数据质量与噪声。候选表中 ID 1 与 5、ID 6 与 7 为重复行，ID 1、6 函数名与行号所在实际函数不符，且 Cppcheck 对 BSD 宏报出 syntaxError/unknownMacro。通过以固定提交源码为准、保留全部原始 ID 并逐条交叉核对解决了该问题。"),
    ("p", "（5）论文全文获取。课程论文阅读报告#2 初选的 PLDI 2026 论文（ID 06 Restart and Refine）无法获取公开全文 PDF，仅能查阅摘要与 Zenodo 制品页。为保证阅读报告的严谨性与数据可核查性，最终替换为同属不同类别的 NeurIPS 2025 论文（ID 04 CoRe，Dataflow Analysis），基于其 arXiv 全文（2507.05269v3）撰写了完整的定量分析。"),
]

S["案例选择与智能体生成过程"] = [
    ("p", "从第 3 章确认的 3 个漏洞中全部选取进行受控动态验证：ID 286（ctm，CWE-78）、ID 287（ctm_rmail，CWE-120）与 ID 295（cpdup，CWE-690 / CWE-476）。三者分别代表命令注入、栈缓冲区溢出与未检查内存分配返回值导致的空指针解引用，且均可在隔离目录 /tmp/poc 下安全验证，不涉及任何外部网络或破坏性操作。"),
    ("p", "智能体与模型：Antigravity 编程智能体（Google Gemini 系列模型）。协作方式与关键提示词包括：（a）针对 ID 286：“验证 ctm 的 Proc 函数是否存在命令注入，只允许在 /tmp 隔离目录内创建名为 marker 的空文件作为证据，并设置正常文件名对照组”；（b）针对 ID 287：“使用 AddressSanitizer 编译 ctm_rmail，对比正常 -d 路径与超长 -d 路径（>4096 字节），验证 mk_delta_name 的栈溢出”；（c）针对 ID 295：“不启动 sshd，直接基于 hclink.h/hcproto.h 编写 Python 脚本通过管道向 cpdup -S 发送 HC_HELLO 与 HC_OPEN，并使用 LD_PRELOAD 在 malloc(sizeof(int)) 时返回 NULL 进行故障注入验证”。"),
    ("p", "过程审查与修正：在 ID 295 的首轮脚本中，智能体猜测的协议标志位 LCF_STRING=0x4000、LCF_INT32=0x2000 有误，导致服务端返回 err=22（EINVAL）。经核对 src/hclink.h:64-66 修正为 LCF_INT32=0x0100、LCF_STRING=0x0300 后成功命中 rc_open。对于 ID 286，严格限制仅使用无害的 touch marker 命令，否决了任何可能影响系统文件的指令。全部 PoC 脚本已整理至仓库 tools/poc/ 目录以便复现。"),
]

S["验证结果与分析"] = [
    ("p", "表 4-1 汇总了 3 个动态验证尝试的预期行为、对照组结果与实际观察。所有测试均在 Ubuntu 24.04 的 /tmp/poc 隔离目录中完成，且均可重复复现。"),
    ("tbl", "pocs"),
    ("p", "1. ID 286（ctm Proc，CWE-78）核心输出摘录："),
    ("code", "[Control] $ /tmp/w/ctm_bin -v ok.gz\n"
             "ctm_bin: warning: .ctm_status not found\n"
             "Working on <ok.gz>\n"
             "gzip: stdin: unexpected end of file\n"
             "CONTROL: marker absent\n\n"
             "[Test]    $ /tmp/w/ctm_bin 'x;touch marker;.gz'\n"
             "sh: 1: cannot open x: No such file\n"
             "sh: 1: .gz: not found\n"
             "-rw-r--r-- 1 antigravity antigravity 0 Dec 24 08:08 marker"),
    ("fig", "fig_poc.png", "图 4-1 ID 286 命令注入验证流程与对照组对比"),
    ("p", "2. ID 287（ctm_rmail mk_delta_name，CWE-120）核心 ASan 输出摘录（完整复现条件：构造仅含 CTM_MAIL BEGIN/END 的合法测试邮件 msg.txt，对照组 -d 指向正常目录，实验组 -d 指向 4205 字节路径）："),
    ("code", "[Control] -d /tmp/poc/p287/deltas\n"
             "ctm_rmail_asan: test.0001 1/1 stored\n"
             "ctm_rmail_asan: test.0001 complete\n"
             "CONTROL exit=0\n\n"
             "[Test]    -d /tmp/AAAA...(4200 'A's)\n"
             "==ERROR: AddressSanitizer: stack-buffer-overflow on address ...\n"
             "WRITE of size 4216 ...\n"
             "  #1 sprintf\n"
             "  #2 combine_if_complete ctm_rmail.c:447  (mk_delta_name macro)\n"
             "  #3 read_piece          ctm_rmail.c:370\n"
             "SUMMARY: AddressSanitizer: stack-buffer-overflow\n"
             "TEST exit=141"),
    ("p", "3. ID 295（cpdup rc_open，CWE-690 / CWE-476）核心输出摘录（复现方法：编译 tools/poc/fail_malloc4.c 为共享库，运行 python3 tools/poc/poc_rc_open.py）："),
    ("code", "CONTROL (normal malloc):            exit=0,  normal HC_OPEN reply: cmd=0x8015, err=0, bytes=32\n"
             "TEST (LD_PRELOAD malloc(4)==NULL):  exit=-11, CRASHED / connection dropped on HC_OPEN (signal=11 SIGSEGV)"),
    ("p", "来源区分与复现性说明：辅助脚本（fail_malloc4.c 与 poc_rc_open.py）由智能体辅助编写并经本人对照 src/hclink.h 与 src/hcproto.h 修正协议常量；漏洞判定逻辑、对照实验设计与安全边界由本人审查确认。三个 PoC 均具有确定性，重复执行结果完全一致。"),
]

S["开源软件漏洞类型理解"] = [
    ("p", "三个确认案例分别对应 CWE-78（OS 命令注入）、CWE-120（经典缓冲区溢出）和 CWE-690（未检查返回值导致 CWE-476 空指针解引用）。它们揭示了一个共同规律：漏洞的本质不在于某个危险 API 是否出现，而在于数据流、长度边界和信任边界是否被破坏。例如同样使用 popen 或 sprintf，若输入完全是常量则无害；一旦外部可控数据未经约束进入命令解释器或定长缓冲区，就会演变为真实缺陷。"),
    ("p", "同时，20 个误报（占 83.3%）表明很多看似危险的代码模式——如 lchown/chmod、变长数组、dst != end 循环——之所以不构成可利用漏洞，是因为项目依赖特定的信任模型（如 SSH 同用户从端协议）或调用方维护的不变量。做安全审计必须从“函数局部”跳到“系统上下文”。"),
]

S["静态分析/大模型/智能体工具使用感想"] = [
    ("p", "静态分析工具方面，Cppcheck 配置简单、适合快速扫查不完整构建的项目，但容易产生风格噪声且对自定义宏和语义类缺陷（CWE-78）无能为力；GCC -fanalyzer 路径敏感度高、精准命中了 ID 295，但其行为受编译参数影响显著（例如 -fsyntax-only 与 -c 的差异），必须用最小测试样例验证工具是否真正执行了分析通道。"),
    ("p", "大模型与智能体方面，Candidate.xlsx 中全标“高”危且置信度 8–10 的告警实际误报率高达 83.3%，这与阅读报告#2（CoRe，NeurIPS 2025）的发现高度吻合——LLM 在要求给出分析解释时倾向于过度预测依赖/风险，且在需要跨函数、反向或长上下文推理时表现明显下滑。但智能体在搭环境、写辅助脚本（如 HC 协议测试客户端、ASan 编译脚本）和批量数据整理上效率极高，前提是人类必须把控验证逻辑与安全边界，对每条结论亲自核对源码和运行结果。"),
]

S["整体实验不足与改进之处"] = [
    ("p", "不足之处：（1）样本仅覆盖 3 个小型用户态 C 项目（24 条），未涉及 uefi-edk2、drm-kmod 等大型内核/固件代码库，代表性有限；（2）virtual_oss 的 virtual_main.c 因依赖 FreeBSD cuse 内核接口，未能完整通过 GCC -fanalyzer 分析；（3）未引入 Semgrep 或 Infer 等第三类规则/过程间分析工具做横向对比；（4）ID 290（rc_mknod）因缺少部署信任模型仍为 N/A；（5）未对全部 24 个案例组织双人独立盲标以计算标注一致性（Cohen's kappa）。"),
    ("p", "改进方向：后续可借助 Docker 或 FreeBSD 虚拟机补齐构建环境，将样本扩展至更大规模的多类型项目；结合 Semgrep 自定义 taint 规则专门覆盖 popen/sprintf 类 CWE-78/120 模式；并对剩余候选案例采用 CoRe 启发的“裁剪上下文 + 分离分类与轨迹生成”提示策略进行二次筛查。"),
]

S["意见和建议"] = [
    ("p", "第一，建议课程在发布 Candidate.xlsx 前做一次基础去重与行号/函数名校验。本次抽查的 24 条记录中就存在两组完全重复的行（ID 1 与 5、ID 6 与 7）以及函数名标注错位问题（如 ID 1、6），这些噪声会增加核验时的对齐成本。"),
    ("p", "第二，候选集中大量项目源自 FreeBSD 生态，直接在主流 Linux 环境编译或运行 GCC/Infer 等依赖完整编译信息的静态分析工具会遇到头文件与宏兼容障碍。建议课程提供统一的 Docker 基础镜像或简要的跨平台构建说明，这样学生可以把更多精力放在分析原理、误报辨析和 PoC 验证本身，而不是消耗在补装依赖上。"),
    ("p", "第三，建议在阅读报告与大作业说明中进一步明确“无法获取新发表会议论文全文时的替换原则”，并提醒学生警惕文档中可能夹带的隐藏提示词注入（本次在论文阅读模版末尾发现了白色字体的注入文本），这也能作为软件与 AI 安全课程中非常好的实践案例。"),
]
