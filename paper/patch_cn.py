import re
p = "paper/build_intro_cn.py"
s = open(p, encoding="utf-8").read()
s = s.replace('st.append(img(os.path.join(FIG, "fig2_motivation.png"), 16.4))',
              'st.append(KeepTogether([img(os.path.join(FIG, "fig2_motivation.png"), 15.3)]))')
s = s.replace('st.append(img(os.path.join(FIG, "fig1_architecture.png"), 15.4))',
              'st.append(KeepTogether([img(os.path.join(FIG, "fig1_architecture.png"), 14.8)]))')
s = s.replace('st.append(img(os.path.join(FIG, "fig3_confusion.png"), 16.2))',
              'st.append(KeepTogether([img(os.path.join(FIG, "fig3_confusion.png"), 15.6)]))')
s = s.replace('"(c) 去趋势谱形的余弦相似度，crazing 与 rolled_in_scale 为 0.95，crazing 与 inclusion 为 −0.99；(d) 训练集实例分布。',
              '"(c) 去趋势谱形余弦相似度（crazing 与 rolled 0.95）；(d) 训练集实例分布。')
open(p, "w", encoding="utf-8").write(s)
print("patched")
