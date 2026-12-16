"""极简 OMML（Office Math Markup Language）构造器。

用途：把论文里的编号公式写成 Word 原生公式对象，而不是"看起来像公式"的纯文本。
只有本任务需要的几个结构（上下标、分式、根式、求和、括号），刻意保持最小实现。
"""
from __future__ import annotations


def r(text: str, italic: bool = True) -> str:
    """一个数学 run。变量斜体，运算符/数字/函数名用 italic=False（正体）。"""
    pr = "" if italic else '<m:rPr><m:sty m:val="p"/></m:rPr>'
    return f'<m:r>{pr}<m:t xml:space="preserve">{text}</m:t></m:r>'


def op(text: str) -> str:
    """运算符与数字：正体，常用于 = + − · 等。"""
    return r(text, italic=False)


def sub(base: str, s: str) -> str:
    return f"<m:sSub><m:e>{base}</m:e><m:sub>{s}</m:sub></m:sSub>"


def sup(base: str, s: str) -> str:
    return f"<m:sSup><m:e>{base}</m:e><m:sup>{s}</m:sup></m:sSup>"


def frac(num: str, den: str) -> str:
    return f"<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>"


def rad(inner: str) -> str:
    """平方根（隐藏次数）。"""
    return (f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/>'
            f"<m:e>{inner}</m:e></m:rad>")


def delim(inner: str, beg: str = "(", end: str = ")") -> str:
    return (f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr>'
            f"<m:e>{inner}</m:e></m:d>")


def math(*parts: str) -> str:
    """把若干片段包成一个 m:oMath 元素。"""
    return '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">' \
           + "".join(parts) + "</m:oMath>"


# ---------------- 论文中的五个公式 ----------------

def eq_inject() -> str:
    """(1) F'_i = F_i + α_i · g_i(c) · H_i"""
    return math(
        sub(r("F"), r("i")), r("′", False), op(" = "),
        sub(r("F"), r("i")), op(" + "),
        sub(r("α"), r("i")), op(" · "),
        sub(r("g"), r("i")), delim(r("c")), op(" · "),
        sub(r("H"), r("i")),
    )


def eq_hsic() -> str:
    """(2) L_HSIC = sqrt( HSIC_k(h_s, h_h) + ε )"""
    inner = (sub(r("HSIC"), r("k")) + delim(sub(r("h"), r("s")) + op(", ") + sub(r("h"), r("h")))
             + op(" + ") + r("ε"))
    return math(sub(r("L"), r("HSIC")), op(" = "),
                f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/>'
                f"<m:e>{inner}</m:e></m:rad>")


def eq_proto() -> str:
    """(3) L_proto = −(1/|M|) Σ_{(b,c)∈M} log softmax_c( z_b·p_c / τ )"""
    return math(
        sub(r("L"), r("proto")), op(" = "), op("−"),
        frac(op("1"), op("|M|")), op(" "),
        sub(r("Σ"), r("(b,c)∈M")), op(" log "),
        sub(r("softmax"), r("c")),
        delim(frac(sub(r("z"), r("b")) + op(" · ") + sub(r("p"), r("c")), r("τ"))),
    )


def eq_margin() -> str:
    """(4) m_c = β · max_{k≠c} cos(p_c, p_k)"""
    return math(
        sub(r("m"), r("c")), op(" = "), r("β"), op(" · "),
        sub(r("max"), r("k≠c")), op(" cos"),
        delim(sub(r("p"), r("c")) + op(", ") + sub(r("p"), r("k"))),
    )


def eq_total() -> str:
    """(5) L = L_det + 0.5 L_HSIC + 0.5 L_proto + 0.2 L_aux + 0.01 mean_i g_i"""
    return math(
        r("L"), op(" = "), sub(r("L"), r("det")), op(" + "), op("0.5 "),
        sub(r("L"), r("HSIC")), op(" + "), op("0.5 "), sub(r("L"), r("proto")),
        op(" + "), op("0.2 "), sub(r("L"), r("aux")), op(" + "), op("0.01 "),
        sub(r("mean"), r("i")), op(" "), sub(r("g"), r("i")),
    )


# ---------------- 正文行内公式 ----------------

def in_xsplit() -> str:
    """x_s = G ∗ x"""
    return math(sub(r("x"), r("s")), op(" = "), r("G"), op(" ∗ "), r("x"))


def in_xhigh() -> str:
    """x_h = x − x_s"""
    return math(sub(r("x"), r("h")), op(" = "), r("x"), op(" − "), sub(r("x"), r("s")))


def in_xsum() -> str:
    """x_s + x_h = x"""
    return math(sub(r("x"), r("s")), op(" + "), sub(r("x"), r("h")), op(" = "), r("x"))


def in_gate() -> str:
    """g_i(c) = 2 σ(W_i c + b_i)"""
    inner = sub(r("W"), r("i")) + op(" ") + r("c") + op(" + ") + sub(r("b"), r("i"))
    return math(sub(r("g"), r("i")), delim(r("c")), op(" = 2"), r("σ"), delim(inner))


def in_eps() -> str:
    """ε = 10^(−8)"""
    return math(r("ε"), op(" = "), sup(op("10"), op("−8")))


def in_lr() -> str:
    """5 × 10^(−4)"""
    return math(op("5×"), sup(op("10"), op("−4")))


def in_z0() -> str:
    """z_0 ∈ R^(512)"""
    return math(sub(r("z"), op("0")), op(" ∈ "), sup(r("R"), op("512")))


def in_P() -> str:
    """P ∈ R^(C×128)"""
    return math(r("P"), op(" ∈ "), sup(r("R"), op("C×128")))


def in_H(k: int) -> str:
    """H_k"""
    return math(sub(r("H"), op(str(k))))


def in_hs(k: str) -> str:
    """h_s / h_h"""
    return math(sub(r("h"), r(k)))


def in_Fi() -> str:
    """F_i"""
    return math(sub(r("F"), r("i")))


def in_alpha() -> str:
    """α_i"""
    return math(sub(r("α"), r("i")))


def in_gmeas() -> str:
    """g = 0.0358 ± 0.0001"""
    return math(r("g"), op(" = 0.0358 ± 0.0001"))


def in_alphag() -> str:
    """α_i g H_i"""
    return math(sub(r("α"), r("i")), op(" "), r("g"), op(" "), sub(r("H"), r("i")))
