# WorldZEngine

UTAU Resampler for Kutizusa\_Mana



■OPENUTAU\_口澄沙マナ専用エンジン\_WorldZEngine 概要■



▲このエンジンについて▲

pyworldなどのライブラリを元に

無生物音源【口澄沙マナ】専用のチューニングを施した

特殊なResamplerです。



主にOPENUTAUで動作テストをしているため、本家UTAUでの動作は保証できません。

また、windowsでの使用を想定しています。



▲このエンジンのチューニングについて▲

口澄沙マナがD4を収録音階とする単音階音源になっており、

それに合わせたチューニングを行っています。



D4をより音程が上になるほどシンガーズフォルマントの強調、

倍音成分、フォルマントの調整を行います。



そのため、通常のworld系エンジンで口澄沙マナを歌わせた時より違う音声が特徴です。



▲フラグについて▲



●G　ジェンダーフラグ -100から100　初期値0

声を太くしたり幼くしたりします。



●B　ブレスフラグ -100から100　初期値0

息成分の調整を行います。



●Z シンガーズフォルマントの強調 0から100　初期値0

説明が難しいのでなんとも言えませんが、いい感じになります。



●W　シンガーズフォルマントの補正 -100から100　初期値0

説明が難しいのでなんとも言えませんが、音の具合が変わります。



●D　このエンジン内での最終音量を変えます。 -100から100　初期値0



一応テンプレートのustxを同封しております。



▲使い方のコツ▲



一部倍音関係の処理で音のつなぎ目でハウリングっぽい音が発生することがありますが、

子音のエンベロープ(子音の長さ)を短く操作することで解消できる場合があります。





▲免責事項・規約など▲

・このエンジンの使用は自己責任でお願いします。

・このエンジンの改良、変更に関する責任を私は負いません。

・組み込み、改造、再配布などを許可します。(MITライセンス)







■Third-party Licenses■

This software uses the following open-source libraries:



PyWorld (MIT License) - Copyright (c) 2016 Jeremy C. C. Hsu



NumPy (BSD 3-Clause License) - Copyright (c) 2005-2024, NumPy Developers



SciPy (BSD 3-Clause License) - Copyright (c) 2001-2002 Enthought, Inc. / 2003-2024, SciPy Developers



Python-SoundFile (BSD 3-Clause License) - Copyright (c) 2013, Bastian Bechtold













