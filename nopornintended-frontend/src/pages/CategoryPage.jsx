import { useParams } from "react-router-dom";
import VideoListsPage from "../component/VideoListsPage";

export default function CategoryPage() {
  const { slug } = useParams();
  return <VideoListsPage categorySlug={slug} />;
}
