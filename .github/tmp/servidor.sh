set -euxo pipefail
W=$RUNNER_TEMP/jf; mkdir -p $W/media $W/config $W/cache; chmod -R 777 $W
docker run -d --name jf -p 8096:8096 -v $W/media:/media -v $W/config:/config -v $W/cache:/cache jellyfin/jellyfin:latest
ff() { docker exec jf /usr/lib/jellyfin-ffmpeg/ffmpeg -loglevel error -y "$@"; }
until curl -sf http://localhost:8096/System/Info/Public | jq -e .Version; do sleep 2; done
docker exec jf mkdir -p /media/pelis /media/series
v() { docker exec jf mkdir -p "$(dirname "$1")"; ff -f lavfi -i testsrc2=s=640x360:d=900:r=5 -f lavfi -i anullsrc -shortest -preset ultrafast "$1"; }
for t in "Sintel (2010)" "Big Buck Bunny (2008)" "Tears of Steel (2012)" "Elephants Dream (2006)" "Cosmos Laundromat (2015)" "Spring (2019)" "Charge (2022)" "Night of the Living Dead (1968)" "Nosferatu (1922)" "The General (1926)"; do
  v "/media/pelis/$t/$t.mp4"
done
for e in 1 2 3; do v "/media/series/Pioneer One (2010)/Season 01/Pioneer One S01E0$e.mp4"; done
docker exec jf sh -c 'echo "<tvshow><title>Pioneer One</title><plot>Un objeto cae del cielo en Montana y un pequeno equipo del gobierno intenta averiguar de donde viene.</plot></tvshow>" > "/media/series/Pioneer One (2010)/tvshow.nfo"'
ff -f lavfi -i "gradients=s=1920x1080:c0=firebrick:c1=navy" -frames:v 1 "/media/series/Pioneer One (2010)/backdrop.jpg"
B=http://localhost:8096
A='MediaBrowser Client="ci", Device="ci", DeviceId="ci", Version="1"'
req() { curl -sSf --retry 5 --retry-all-errors -H "Authorization: $A" -H 'Content-Type: application/json' "$@"; }
req $B/Startup/User
req -X POST $B/Startup/Configuration -d '{"ServerName":"Julenflix & Nahia","UICulture":"es-ES","MetadataCountryCode":"ES","PreferredMetadataLanguage":"es"}'
req -X POST $B/Startup/User -d '{"Name":"admin","Password":"admin"}'
req -X POST $B/Startup/Complete
T=$(req -X POST $B/Users/AuthenticateByName -d '{"Username":"admin","Pw":"admin"}' | jq -r .AccessToken)
A="$A, Token=\"$T\""
req -X POST "$B/Library/VirtualFolders?name=Peliculas&collectionType=movies&refreshLibrary=true" -d '{"LibraryOptions":{"Enabled":true,"PathInfos":[{"Path":"/media/pelis"}],"EnableRealtimeMonitor":false}}'
req -X POST "$B/Library/VirtualFolders?name=Series&collectionType=tvshows&refreshLibrary=true" -d '{"LibraryOptions":{"Enabled":true,"PathInfos":[{"Path":"/media/series"}],"EnableRealtimeMonitor":false}}'
for u in Julen:royalblue Rayo:darkslateblue Nahia:hotpink Alain:gray Ainhoa:tan; do
  n=${u%:*}; c=${u#*:}
  U=$(req -X POST $B/Users/New -d "{\"Name\":\"$n\",\"Password\":\"\"}")
  id=$(jq -r .Id <<<"$U")
  req -X POST $B/Users/$id/Policy -d "$(jq '.Policy|.IsHidden=false|.EnableAllFolders=true' <<<"$U")"
  ff -f lavfi -i "gradients=s=400x400:c0=$c:c1=black:x0=0:y0=0:x1=400:y1=400" -frames:v 1 /tmp/$n.png
  docker cp jf:/tmp/$n.png /tmp/$n.png
  base64 -w0 /tmp/$n.png | curl -sSf -X POST -H "Authorization: $A" -H 'Content-Type: image/png' --data-binary @- "$B/UserImage?userId=$id"
done
req $B/Users/Public | jq -c '.[].Name'
req -X POST $B/Library/Refresh
n=0
for i in $(seq 60); do
  n=$(req "$B/Items?recursive=true&includeItemTypes=Movie,Series&imageTypes=Backdrop" | jq .TotalRecordCount)
  [ "$n" -ge 8 ] && break
  sleep 3
done
if [ "$n" -lt 8 ]; then req $B/Library/VirtualFolders | jq -c .; docker exec jf ls -laR /media; docker logs jf 2>&1 | tail -80; exit 1; fi

echo "$A" > /tmp/admin
A="MediaBrowser Client=\"ci\", Device=\"tv\", DeviceId=\"tv\", Version=\"1\""
req -X POST $B/Users/AuthenticateByName -d '{"Username":"Alain","Pw":""}' > /tmp/alain.json
A="$A, Token=\"$(jq -r .AccessToken /tmp/alain.json)\""; ME=$(jq -r .User.Id /tmp/alain.json)
IDS=($(req "$B/Items?userId=$ME&recursive=true&includeItemTypes=Movie&sortBy=SortName" | jq -r '.Items[].Id'))
req -X POST "$B/UserPlayedItems/${IDS[1]}?userId=$ME" >/dev/null
req -X POST "$B/UserFavoriteItems/${IDS[1]}?userId=$ME" >/dev/null
req -X POST "$B/UserItems/${IDS[2]}/UserData?userId=$ME" -d '{"PlaybackPositionTicks":2400000000}' >/dev/null
req "$B/Items?userId=$ME&recursive=true&includeItemTypes=Movie,Series&fields=Overview" | jq -c '.Items[]|[.Name,.ImageTags,(.BackdropImageTags|length),.Overview[0:60]]'
cat > /tmp/fn.sh <<F
B=$B; ME=$ME
A='$A'
F
cat >> /tmp/fn.sh <<'F'
id() { curl -sS -G -H "Authorization: $A" "$B/Items" -d userId=$ME -d recursive=true -d "includeItemTypes=${2:-Movie}" --data-urlencode "searchTerm=$1" | jq -r '.Items[0].Id'; }
visto() { curl -sS -o /dev/null -X ${2:-POST} -H "Authorization: $A" "$B/UserPlayedItems/$1?userId=$ME"; }
F
. /tmp/fn.sh
SIN=$(id Sintel)
for i in "${IDS[@]}"; do [ $i = $SIN ] || [ $i = ${IDS[2]} ] || visto $i; done
visto $(id "Pioneer One" Series)
echo ${IDS[2]} > /tmp/cosmos
curl -sS -X DELETE -H "Authorization: $(cat /tmp/admin)" "$B/Items/${IDS[2]}/Images/Logo" || true
visto ${IDS[2]}
