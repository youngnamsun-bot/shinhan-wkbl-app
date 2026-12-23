#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
인천 신한은행 에스버드 WKBL 2026-27시즌 대시보드 데이터 자동 수집 스크립트
- GitHub Actions에서 매일 오전 8시(KST) / UTC 23:00에 자동 실행됩니다.
- 수집 결과는 data.json 파일로 저장되며, index.html 대시보드에서 fetch('./data.json')로 읽어갑니다.
"""

import json
import os
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup

# 한국 시간(KST) 기준 현재 시각
KST = timezone(timedelta(hours=9))
NOW_KST = datetime.now(KST)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}

DATA_FILE = "data.json"


def load_existing_data() -> dict:
    """크롤링 실패 시 기존 데이터를 유지하기 위해 이전 data.json을 불러옵니다."""
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[경고] 기존 {DATA_FILE} 로드 실패: {e}")

    # 최초 실행 시 기본 템플릿 반환
    return {
        "season": "2026-27",
        "team": "인천 신한은행 에스버드",
        "lastUpdated": NOW_KST.strftime("%Y-%m-%d %H:%M KST"),
        "standings": [],
        "players": [],
        "headToHead": [],
        "schedule": [],
        "reviews": [],
    }


def fetch_wkbl_standings():
    """
    WKBL 공식 홈페이지 또는 네이버 스포츠에서 팀 순위를 수집합니다.
    * 주의: 시즌 중 웹페이지 HTML 구조(CSS 선택자)가 변경될 경우
      아래 파싱 로직의 클래스명/태그를 최신 구조에 맞게 수정해 주세요.
    """
    url = "https://www.wkbl.or.kr/game/result/team_rank.asp"
    standings = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.encoding = res.apparent_encoding or "utf-8"
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")

        rows = soup.select("table.table_type01 tbody tr")
        if not rows:
            rows = soup.select("table tbody tr")

        for row in rows:
            cols = [td.get_text(strip=True) for td in row.select("td, th")]
            if len(cols) >= 6:
                try:
                    standings.append({
                        "rank": int(cols[0].replace("위", "").strip()),
                        "team": cols[1],
                        "games": int(cols[2]) if cols[2].isdigit() else 0,
                        "wins": int(cols[3]) if cols[3].isdigit() else 0,
                        "losses": int(cols[4]) if cols[4].isdigit() else 0,
                        "winRate": cols[5],
                        "gb": cols[6] if len(cols) > 6 else "-",
                    })
                except ValueError:
                    continue

        if standings:
            print(f"[성공] 팀 순위 {len(standings)}개 팀 수집 완료")
        else:
            print("[안내] 순위 테이블을 찾지 못해 기존 데이터를 유지합니다.")
    except Exception as e:
        print(f"[오류] 팀 순위 수집 실패: {e}")

    return standings


def fetch_shinhan_players():
    """신한은행 에스버드 선수별 주요 기록을 수집합니다."""
    url = "https://www.wkbl.or.kr/player/player_record.asp"
    players = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.encoding = res.apparent_encoding or "utf-8"
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")

        rows = soup.select("table tbody tr")
        for row in rows:
            cols = [td.get_text(strip=True) for td in row.select("td")]
            # 신한은행 소속 선수 행 필터링 (실제 테이블 열 순서에 맞게 조정 가능)
            if len(cols) >= 8 and ("신한은행" in row.get_text()):
                players.append({
                    "name": cols[0],
                    "pos": cols[1] if len(cols) > 1 else "-",
                    "gp": cols[2] if len(cols) > 2 else "0",
                    "pts": cols[3] if len(cols) > 3 else "0.0",
                    "reb": cols[4] if len(cols) > 4 else "0.0",
                    "ast": cols[5] if len(cols) > 5 else "0.0",
                    "stl": cols[6] if len(cols) > 6 else "0.0",
                    "blk": cols[7] if len(cols) > 7 else "0.0",
                })

        if players:
            print(f"[성공] 선수 기록 {len(players)}명 수집 완료")
        else:
            print("[안내] 선수 기록 테이블을 찾지 못해 기존 데이터를 유지합니다.")
    except Exception as e:
        print(f"[오류] 선수 기록 수집 실패: {e}")

    return players


def main():
    print(f"=== WKBL 데이터 업데이트 시작: {NOW_KST.strftime('%Y-%m-%d %H:%M:%S KST')} ===")
    data = load_existing_data()

    # 1. 팀 순위 업데이트
    standings = fetch_wkbl_standings()
    if standings:
        data["standings"] = standings

    # 2. 선수 기록 업데이트
    players = fetch_shinhan_players()
    if players:
        data["players"] = players

    # 업데이트 타임스탬프 갱신
    data["lastUpdated"] = NOW_KST.strftime("%Y-%m-%d %H:%M KST")

    # 3. data.json 저장
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"=== {DATA_FILE} 저장 완료 ({data['lastUpdated']}) ===")


if __name__ == "__main__":
    main()
