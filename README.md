# 음의 시작점 분석을 활용한 WAV 루프 자동 생성기

## 주제와 연계 강의

음악을 짧게 잘라 반복할 때, 마지막 음에서 다음 반복의 첫 음으로 넘어가는 타이밍이 어색해질 수 있다. 이 프로젝트는 사용자가 입력한 시작 시간과 목표 길이로 **고정 컷**을 만들고, 목표 끝점 근처에서 시작부와 음 간격이 비슷한 **자동 컷**을 찾는다.

**소프트웨어랩 1강 사인파·WAV**에서 다룬 오디오 샘플과 샘플링 주파수를 이용해 시간을 샘플 위치로 바꾸고 편집 결과를 16비트 PCM WAV로 저장한다. 10 ms 구간별 RMS 에너지 상승으로 음의 시작점을 검출한다. 목표 끝점의 ±1.25초 범위에 있는 후보에 음 간격 차이와 목표 길이에서 벗어난 정도를 반영해 점수를 매긴다. 각 컷은 네 번 반복하고 0, 20, 150, 300 ms 크로스페이드 버전을 만든다.

## 개발 환경

| 항목 | 검증 환경 |
| --- | --- |
| 운영체제 | Windows 11 |
| 언어 | Python 3.12.0rc3 |
| NumPy | 2.4.6 |
| SoundFile | 0.14.0 |
| Matplotlib | 3.10.9 |

## 실행 방법

Python 스크립트는 라이브러리를 설치한 뒤 바로 실행할 수 있다. 아래 명령은 제출 폴더 최상위에서 PowerShell로 실행한다.

1. `loop_editor.py`를 `src/`에 둔다.
2. 아래 **참고 출처와 음원**의 링크에서 원본을 내려받는다. 쇼팽 FLAC 파일은 `data/chopin.flac`, 수자 OGG 파일은 `data/sousa.ogg`로 저장한다. 확장자는 그대로 사용한다. 쇼팽 원본은 50 MB를 넘으므로 아래 다운로드 링크로 제공한다.
3. 라이브러리를 설치하고 두 곡을 분석한다.

```powershell
py -3.12 -m pip install numpy==2.4.6 soundfile==0.14.0 matplotlib==3.10.9
py -3.12 .\src\loop_editor.py --track .\data\chopin.flac 9 8 --track .\data\sousa.ogg 4 8
```

`--track` 뒤에는 파일 경로, 시작 시간(초), 목표 길이(초)를 넣는다. 실행 결과는 스크립트와 같은 위치의 `src/loop_comparison/`에 저장된다.

| 생성 파일 | 내용 |
| --- | --- |
| `fixed_sample.wav`, `auto_sample.wav` | 반복하기 전 단일 샘플 |
| `fixed_0ms.wav` 등, `auto_0ms.wav` 등 | 곡별로 고정 컷과 자동 컷을 네 번 반복한 WAV. 파일명의 숫자는 크로스페이드 길이 |
| `candidates.csv` | 곡별 자동 끝점 후보와 선택 점수 |
| `rhythm_comparison.csv`, `rhythm_comparison.png` | 두 곡의 이음새 리듬 오차 수치와 막대그래프 |

## 결과 요약

| 음원 | 시작점 | 고정 컷 끝점 | 자동 컷 끝점 | 고정 컷 오차 | 자동 컷 오차 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 쇼팽 〈즉흥환상곡〉 | 9.00초 | 17.00초 | 16.46초 | 44.4% | 0.0% |
| 수자 〈성조기여 영원하라〉 | 4.00초 | 12.00초 | 11.35초 | 66.7% | 25.0% |

끝점 선택의 효과를 비교하기 위해 크로스페이드 0 ms 조건에서 측정했다. 시작부에서 검출한 첫 네 음 간격의 중앙값을 기준으로 삼고, 마지막 음에서 다음 반복의 첫 음까지 걸리는 시간의 상대 오차를 구했다. 두 샘플에서 자동 컷의 오차가 더 낮았다. 이 수치는 검출된 음의 타이밍을 평가하며, 멜로디와 마디 연결의 자연스러움은 같은 페이드 길이의 음원을 들어 비교할 수 있다.

## AI 활용 내역

| 도구 | 용도 | 검증 방법 |
| --- | --- | --- |
| ChatGPT (Codex) | 샘플 자르기, 크로스페이드, 자동 끝점 탐색, CSV 및 비교 그래프 코드 초안 작성 | 실제 음원 두 곡으로 스크립트를 실행했다. 8초 고정 컷과 32초 무페이드 반복 WAV를 확인하고, 끝점과 오차 수치를 결과 CSV 및 그래프와 대조했다. |

## GitHub 저장소

"https://github.com/gocks3265-design/Term-Project"

## 참고 출처와 음원

- 소프트웨어랩 1강 사인파·WAV 강의자료.
- 프레데리크 쇼팽, 〈즉흥환상곡〉 Op. 66, Frank Lévy 연주. Musopen이 녹음을 퍼블릭 도메인으로 공개했다. 9초부터 사용했으며 구간 자르기, 반복, 크로스페이드를 적용했다. [Wikimedia Commons에서 FLAC 받기](https://commons.wikimedia.org/wiki/File:Chopin_-_Impromptu_No._4_in_C-sharp_minor%2C_Op._66_%27Fantaisie-Impromptu%27_%28Frank_Levy%29.flac)
- 존 필립 수자, 〈성조기여 영원하라〉, 미국 해병대 군악대 2017년 연주. Wikimedia Commons에 작곡과 녹음 모두 퍼블릭 도메인으로 표시되어 있다. 4초부터 사용했으며 구간 자르기, 반복, 크로스페이드를 적용했다. [Wikimedia Commons에서 OGG 받기](https://commons.wikimedia.org/wiki/File:Sousa%27s_%22The_Stars_and_Stripes_Forever%22_-_United_States_Marine_Band_%282017%29.ogg)
