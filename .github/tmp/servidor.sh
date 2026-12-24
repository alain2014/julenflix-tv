set -euxo pipefail
W=$RUNNER_TEMP/jf; mkdir -p $W/media $W/config $W/cache; chmod -R 777 $W
docker run -d --name jf -p 8096:8096 -v $W/media:/media -v $W/config:/config -v $W/cache:/cache jellyfin/jellyfin:latest
ff() { docker exec jf /usr/lib/jellyfin-ffmpeg/ffmpeg -loglevel error -y "$@"; }
until curl -sf http://localhost:8096/System/Info/Public | jq -e .Version; do sleep 2; done
i=0
for c in crimson steelblue darkgreen indigo darkorange teal maroon slategray; do
  i=$((i+1)); d="/media/Pelicula $i (200$i)"
  docker exec jf mkdir -p "$d"
  ff -f lavfi -i color=c=$c:s=320x180:d=600:r=1 "$d/Pelicula $i (200$i).mp4"
  ff -f lavfi -i "gradients=s=600x900:c0=$c:c1=black:x0=0:y0=0:x1=600:y1=900" -frames:v 1 "$d/poster.jpg"
done
B=http://localhost:8096
A='MediaBrowser Client="ci", Device="ci", DeviceId="ci", Version="1"'
req() { curl -sSf --retry 5 --retry-all-errors -H "Authorization: $A" -H 'Content-Type: application/json' "$@"; }
req $B/Startup/User
req -X POST $B/Startup/Configuration -d '{"ServerName":"Julenflix & Nahia","UICulture":"es-ES","MetadataCountryCode":"ES","PreferredMetadataLanguage":"es"}'
req -X POST $B/Startup/User -d '{"Name":"admin","Password":"admin"}'
req -X POST $B/Startup/Complete
T=$(req -X POST $B/Users/AuthenticateByName -d '{"Username":"admin","Pw":"admin"}' | jq -r .AccessToken)
A="$A, Token=\"$T\""
req -X POST "$B/Library/VirtualFolders?name=Peliculas&collectionType=movies&refreshLibrary=true" -d '{"LibraryOptions":{"Enabled":true,"PathInfos":[{"Path":"/media"}],"EnableRealtimeMonitor":false}}'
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
for i in $(seq 40); do
  n=$(req "$B/Items?recursive=true&includeItemTypes=Movie" | jq .TotalRecordCount)
  [ "$n" -ge 8 ] && break
  sleep 3
done
if [ "$n" -lt 8 ]; then req $B/Library/VirtualFolders | jq -c .; docker exec jf ls -laR /media; docker logs jf 2>&1 | tail -80; exit 1; fi

A="MediaBrowser Client=\"ci\", Device=\"tv\", DeviceId=\"tv\", Version=\"1\""
req -X POST $B/Users/AuthenticateByName -d '{"Username":"Alain","Pw":""}' > /tmp/alain.json
A="$A, Token=\"$(jq -r .AccessToken /tmp/alain.json)\""; ME=$(jq -r .User.Id /tmp/alain.json)
IDS=($(req "$B/Items?userId=$ME&recursive=true&includeItemTypes=Movie&sortBy=SortName" | jq -r '.Items[].Id'))
req -X POST "$B/UserPlayedItems/${IDS[1]}?userId=$ME" >/dev/null
req -X POST "$B/UserFavoriteItems/${IDS[1]}?userId=$ME" >/dev/null
req -X POST "$B/UserItems/${IDS[2]}/UserData?userId=$ME" -d '{"PlaybackPositionTicks":2400000000}' >/dev/null
