# content-pd-toolkit (한국어)

숏폼 영상과 SNS 카드뉴스 제작을 위한 작은 스크립트 모음입니다. 광고·콘텐츠 PD가 실제 작업에서 쓰던 것을 범용으로 정리했습니다.

| 폴더 | 하는 일 |
|---|---|
| `premiere_sfx/` | **편집이 끝난 프리미어 시퀀스**에 효과음을 FCP7 XML로 넣습니다. 소리 시작점에 맞춰 자르고, 음량을 버전 붙은 WAV에 굽고, 빈 트랙 쌍에 넣은 새 XML과 스템·미리듣기를 만듭니다. 효과음 폴더를 직접 "들어서" 목록을 만들고 영어 문장으로 검색하는 스크립트도 있습니다. |
| `cardnews_psd/` | HTML/CSS로 만든 카드(인스타 4:5 캐러셀 등)를 **레이어가 나뉜 포토샵 PSD**(편집 가능한 텍스트 레이어)와 PNG로 바꿉니다. |

`skills/`에는 같은 작업을 Claude Code 에이전트가 진행할 수 있게 하는 스킬이 들어 있습니다.

## premiere_sfx

프리미어에서 겪은 문제를 규칙으로 넣었습니다.
- **XML에 Gain 효과를 넣지 않고 WAV에 음량을 굽습니다.** 음수 Gain이 들어간 클립이 타임라인에서 무음으로 재생됐습니다.
- **버전마다 새 파일 이름·새 폴더를 씁니다.** 같은 이름으로 덮어쓰면 프리미어가 예전 캐시를 재생합니다.
- 효과음을 미리 당기지 않고, 대신 소스를 소리 시작 지점에서 잘라 첫 샘플부터 소리가 나게 합니다(앞 무음 10ms 초과 시 경고). 우쉬는 가장 큰 지점을 맞출 수 있습니다.
- 16bit 48kHz 스테레오, 빈 스테레오 트랙 쌍에 L/R 클립을 묶어 넣고 원본 트랙은 건드리지 않습니다. 겹치는 큐가 많으면 트랙 쌍을 자동으로 추가합니다.
- 맥 경로는 NFD로 바꾼 뒤 퍼센트 인코딩합니다.

필요한 것: ffmpeg, Python 3.9+, `pip install numpy soundfile lxml`.
목록·검색 스크립트는 Python 3.10+와 `pip install "earshot[listen] @ git+https://github.com/Leonxlnx/earshot"`가 필요합니다(PyPI의 `earshot`은 다른 프로젝트입니다. 첫 실행 때 모델 약 1.1GB를 받습니다).

```bash
cd premiere_sfx
python3 examples/make_demo.py demo
python3 premiere_sfx_xml.py --xml demo/sequence.xml --plan demo/plan.json \
    --media-dir "$PWD/demo/out" --out demo/out --ref-lufs -18
```

실제 사용: 프리미어에서 *파일 › 내보내기 › Final Cut Pro XML*과 MP4를 내보내고, `plan.json`(큐 id·시각·소스·음량)을 쓴 뒤 `--video 편집본.mp4 --media-dir "<WAV가 놓일 맥 절대경로>"`로 실행합니다. 수정할 때마다 `--version v2`와 새 폴더를 씁니다. `rel`은 나레이션 대비 LU입니다(작은 소리 −15, 보통 −10, 강조 −5, 최대 −3).

먼저 확인만 하려면 `--dry-run`을 붙입니다. 큐마다 시각·프레임·길이·게인·트랙 쌍·파일 이름을 표로 보여 주고 파일은 만들지 않습니다(`--media-dir`, `--out` 없이 실행 가능).

효과음 목록·검색:
```bash
python3 sfx_catalog.py ~/효과음 ./sfx_index --flag-rules examples/flag_rules.example.json
python3 pick_sfx.py ./sfx_index "a soft cloth landing on a table" --safe
```
`--flag-rules`로 라이선스가 확인되지 않은 소스(출처 불명, 미확인 스톡, 욕설)를 표시하고 `--safe`로 뺍니다. **효과음 라이브러리의 라이선스는 사용자 책임입니다.**

## cardnews_psd

```bash
pip install playwright pillow && playwright install chromium   # 또는 CHROME_PATH에 설치된 크롬 경로
cd cardnews_psd
python3 render.py examples/demo_design.py --out out/png
python3 layers.py examples/demo_design.py --out out/psd_src
python3 mkjsx.py out/psd_src --font-prefix Pretendard-
```
포토샵에서 *파일 › 스크립트 › 찾아보기…*로 `make_psd.jsx`를 실행하면 `out/PSD/<스타일>/`과 `out/PNG/<스타일>/`에 저장됩니다.
- 카드 루트 `<div class="c">`의 직계 자식마다 투명 PNG 레이어 하나(`.grid` 콜라주는 칸마다 하나)
- 텍스트는 브라우저에서 글자 단위로 재서(줄바꿈·베이스라인·크기·굵기·색·자간·정렬) 스타일 런이 있는 **편집 가능한 텍스트 레이어**로 다시 만듭니다.
- 이모지는 이모지 폰트 텍스트로 넣습니다(기본 `AppleColorEmoji`). `data-keep`을 단 요소(로고타입 등)는 이미지로 남깁니다.
- PSD에 쓰는 폰트는 포토샵이 도는 컴퓨터에 설치돼 있어야 합니다.

## 라이선스
MIT. 외부 도구는 각자의 라이선스를 따릅니다(earshot: MIT, Pretendard: SIL OFL 1.1).
